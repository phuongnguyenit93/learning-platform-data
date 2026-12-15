# Salt encoding: storing exact salt bytes, proper formats, and consistent verification

In a secure password storage system, every password should be processed by a **password hashing** algorithm such as Argon2id, scrypt, bcrypt, or PBKDF2 with a **unique random salt**. A salt ensures two users with the same password still produce different hash records, limiting computation reuse and precomputed hash tables if the database or backups are leaked.

A salt is fundamentally a **sequence of bytes**, whereas databases, JSON, APIs, or password hash strings often store **text**. Converting bytes into text is called **salt encoding**. While it may appear to be a mere storage detail, choosing or implementing encoding incorrectly can lock users out of logging in, render hash records unrecoverable, or cause an application to inadvertently produce salts with less randomness than intended.

This lesson focuses on **generating salts, representing and reading salts back without altering byte values**, comparing Base64/hex and self-describing formats, validating inputs before running a KDF, and illustrating safe integration in password creation and verification flows.

## 1. A salt is random bytes, not an arbitrary character string

A salt is data chosen by a **cryptographically secure pseudorandom number generator (CSPRNG)**, independently for each password verifier creation. A common example is **16 random bytes**, equivalent to 128 bits of value space before encoding.

- **Salts are random:** never use a username, email, date of birth, timestamp, or fixed string directly as a salt.
- **Salts are unique:** two hash creations, even for the same password, should have independently generated fresh salts.
- **Salts do not need to be secret:** normally they are stored right alongside the password hash so the library can verify later.
- **A pepper is different:** if used, a pepper is an independently managed secret and should not be stored next to the hash table.
- **Salts do not replace work factors:** knowing the salt does not stop an attacker from guessing; Argon2id/scrypt/bcrypt/PBKDF2 must have appropriate cost parameters.

Example of 16 hypothetical bytes represented in hex:

```text
Salt bytes (16 bytes):
  8e 4a 02 b1 76 2d f9 30 ac 05 6c d8 13 7b e2 49

Hex of the SAME byte sequence:
  8e4a02b1762df930ac056cd8137be249
```

Hex is a **display representation**, not a new salt. If converted properly from hex to Base64, the hash verifies using the exact same original byte sequence.

### Storing a hex string vs. using the hex characters as the salt

Given the 16 bytes above:

- `bytes.fromhex("8e4a02b1...")` reconstructs the exact original bytes.
- `"8e4a02b1...".encode("utf-8")` produces **32 ASCII bytes**, consisting of the bytes encoding the characters `8`, `e`, `4`, `a`…; that is **not** the original 16-byte salt.

This is an especially dangerous bug when migrating across services written in different programming languages. At verification time, you must **decode the salt string back to bytes** before feeding those bytes into the KDF, instead of hashing the representational character string.

## 2. Encoding and hashing are two different operations

**Encoding** only changes representation and can recover the original data:

```text
16-byte salt --hex encode--> 32 ASCII characters
             <--hex decode--

16-byte salt --Base64 encode--> 24 characters (padded)
             <--Base64 decode--
```

**Password hashing** uses the password, salt, and cost parameters to compute a password verification value. There is no “decode password hash back to original password” step:

```mermaid
flowchart TD
    A[CSPRNG generates byte salt] --> B[Salt bytes]
    B --> C[Password KDF: Argon2id, scrypt, bcrypt, or PBKDF2]
    P[User password] --> C
    K[Algorithm and cost parameters] --> C
    C --> D[Derived hash bytes or verifier string]
    B --> E[Encode salt in storage format]
    E --> F[(Record: algorithm, parameters, salt, hash)]
    D --> F
    F --> G[Read metadata, decode salt, and verify]
    G --> H{Candidate password matches?}
```

Do not mistake **Base64 for security encryption**. Base64 and hex are unkeyed and trivially reversible. An adversary who steals a hash DB can typically read both the salt and parameters. Protection comes from hard-to-guess passwords, a **high-cost KDF**, unique salts, and data access controls; not from hiding how the salt is encoded.

## 3. Comparing hex, Base64, and Base64url

Three common representations for binary data:

| Encoding | Character set | Padding | Length for 16-byte salt | Pros / notes |
| --- | --- | --- | --- | --- |
| **Hex** | `0-9a-f` or uppercase `A-F` | Not needed | **32 characters** | Easy to inspect, debug, and compare; double the character count vs. bytes |
| **Standard Base64 RFC 4648** | `A-Z`, `a-z`, `0-9`, `+`, `/` | Usually uses `=` | **24 characters**, usually ending in `==` for 16 bytes | More compact than hex; requires clear padding convention |
| **Base64url** | `A-Z`, `a-z`, `0-9`, `-`, `_` | May include or omit `=` per protocol | **24 characters padded or 22 characters unpadded** | Convenient for URL-safe data; must state padding rules explicitly |

Each style **can represent the exact same 16-byte salt**; none increases the randomness of the salt. For example, 16 randomly generated bytes still have 128 bits of value space whether shown as 32 hex digits or 22 unpadded Base64url characters.

### Same format with different conventions can still be incompatible

You must also agree on:

- **Character set:** standard Base64 has `+` and `/`; Base64url replaces them with `-` and `_`.
- **Padding:** one side requires `=`, while another forbids `=`.
- **Case sensitivity:** Base64 is **case-sensitive**; never alter case during storage or comparison.
- **Canonical rule:** the same byte sequence must have one unique canonical representation under the protocol.
- **Length limits:** check the byte length **after decoding**, not merely the outer character count.

For instance, 16 bytes can produce a 22-character unpadded Base64url string, yet that **does not mean all 22 characters carry independent random data**. Certain bits in the final character are constrained by the encoding mechanics, and non-canonical variants should be rejected when the protocol requires a single canonical representation.

### Quick conversion table

| Raw salt | Hex | Padded Base64 | Unpadded Base64 |
| --- | ---: | ---: | ---: |
| 16 bytes | 32 chars | 24 chars | 22 chars |
| 24 bytes | 48 chars | 32 chars | 32 chars |
| 32 bytes | 64 chars | 44 chars | 43 chars |

Base64url lengths match standard Base64 under the same padding rule; the difference is primarily the character alphabet.

## 4. Salt encoding in self-describing password hash strings

Not every system stores the salt in a separate column. Many password hashing libraries provide a **complete encoded verifier string** containing the algorithm, version, parameters, salt, and hash output. This is usually simpler and less error-prone than inventing a custom format.

### Argon2id example in PHC format

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

This is only an **illustrative skeleton**, not a valid hash string for verification.

Meaning:

- `argon2id`: Argon2 variant name.
- `v=19`: Argon2 version in common syntax.
- `m=65536,t=3,p=1`: memory cost, pass count, and parallelism; `m` is in KiB.
- `<salt-base64>`: salt data represented in Base64 per format convention.
- `<hash-base64>`: derived output encoded for text storage.

In typical PHC strings, salt and hash values use **unpadded** Base64 per library syntax. Do not arbitrarily treat it as Base64url, append `=`, change `/` to `_`, or lowercase characters unless the library specifies doing so.

**Preferred integration approach:** store the exact string returned by `PasswordHasher.hash()` and call `PasswordHasher.verify()` with that string. Avoid splitting on `$` and decoding the salt manually for verification unless you are building a thoroughly reviewed format converter.

### bcrypt example

A bcrypt string typically has a structure like:

```text
$2b$12$<22-char-salt><31-char-hash>
```

In the common bcrypt format, a **16-byte salt** is represented as **22 characters** using bcrypt's Base64 variant, which is **not identical to standard Base64**. Bcrypt's alphabet and encoding have specific rules; never run standard Base64 and splice the result into a bcrypt string.

Beyond salt encoding, bcrypt also has a common **72-byte** password input limit; that is a **password** processing limit, not the salt length. When maintaining legacy bcrypt, let a trusted library handle format, salt, version, and input limits.

### PBKDF2 and scrypt

PBKDF2 and scrypt can appear in different storage formats depending on the library or platform. There is no **single** storage string that every PBKDF2/scrypt library must use. If you must design a custom format, record at least:

| Field | Example content | Reason |
| --- | --- | --- |
| `scheme` / `version` | `pbkdf2-hmac-sha256-v2` | Identifies which parser and algorithm to use |
| `parameters` | PBKDF2: iterations; scrypt: N/r/p | Verifies the record's exact work factor |
| `salt_encoding` or scheme convention | `base64url-no-padding` | Identifies how to decode accurately |
| `salt` | Encoded string of the random salt | Restores the exact bytes originally used |
| `derived_key` / `digest` | Encoded output bytes | Used for comparison after derivation |
| `input_policy` when needed | `utf8-exact-v1` or `nfc-v1` | Ensures consistent conversion of Unicode passwords to bytes |

If the format itself dictates salt encoding, storing `salt_encoding` per account is unnecessary; use an explicit **scheme version** to prevent records from mixing rules.

## 5. Designing records for safe re-reading

An illustrative logical structure for PBKDF2 might look like:

```yaml
password_verifier:
  scheme: "pbkdf2-hmac-sha256-demo-v2"
  iterations: 450000          # Illustrative, not a recommended iteration count
  salt_format: "base64url-nopad"
  salt: "<22 Base64url chars of 16-byte salt>"
  digest: "<43 Base64url chars of 32-byte derived key>"
  input_policy: "utf8-exact-v1"
```

Both `salt` and `digest` are readable fields inside the record, **not encryption keys**. `iterations` and `scheme` are not secrets either. In multi-version applications, you must know the legacy policy to verify before rehashing.

A practical database schema can choose either approach:

1. **A single text `password_hash` column** holding the complete library-generated self-describing string; generally preferred when the library supports a stable format.
2. **Separate structured fields** such as `scheme`, `parameters`, `salt`, and `digest`; useful for KDFs lacking a standard string format, though requiring stricter validation and versioning.

With binary fields, a database can store the salt directly in an appropriate `BINARY`/`VARBINARY`/`BYTEA` column instead of Base64. In that case, **there is no need to text-encode inside the DB**. Convert to a text form only when passing through JSON, configs, or protocols lacking binary support, and decode back when reading.

### Be careful with collation and string processing

Encoded salts and verifiers are **byte-sensitive** data:

- Avoid `lowercase`, `uppercase`, `trim`, or Unicode normalization on Base64/hex/verifier strings.
- If matching or indexing on encoded strings, use appropriate **case-sensitive and byte-equivalent** rules; case-insensitive collations can cause logic bugs.
- Choose a column length large enough for the **entire verifier string**, even if parameters or algorithms change in the future; never silently truncate the salt or hash.
- When building JSON, ensure `+`, `/`, `=`, and `$` characters remain intact per format rules; do not confuse URL path encoding with hash encoding.
- Never insert verifier strings into URLs, logs, or telemetry merely because they are “not plaintext passwords”. They remain sensitive authentication material in a breach context.

## 6. Storage and verification flow: decode before running the KDF

A basic workflow when an application manages a custom format:

```mermaid
flowchart TD
    A[Register / change password] --> B[CSPRNG generates salt bytes]
    B --> C[KDF on password + salt bytes + cost]
    C --> D[Encode salt and digest using fixed versioned rules]
    D --> E[(Store scheme, params, salt text, digest text)]
    E --> F[Login: read record and validate metadata]
    F --> G[Decode salt and digest back to bytes]
    G --> H[Check length and canonical encoding]
    H --> I[Re-run KDF with candidate password and salt bytes]
    I --> J[Compare digests safely]
    J --> K{Match?}
    K -->|Yes| L[Proceed with auth, consider rehash]
    K -->|No| M[Reject authentication]
```

**Three main validation boundaries:**

1. **Before decoding:** cap string size, check alphabet, version, and data types; do not let a multi-megabyte string exhaust decoder memory.
2. **After decoding:** verify the **byte length** of the salt/digest per policy; do not trust the outer `salt` character count as proof.
3. **Before running the KDF:** accept only approved parameters/algorithms. A tampered record with an enormous work factor can cause abnormal CPU/RAM usage during login.

**Never substitute an empty string, default salt, or new salt for a malformed salt** during verification. If a salt cannot be decoded or fails format checks, treat the record as a verification/data error requiring investigation rather than silently substituting a value and retrying.

## 7. Python: canonical salt encoding and decoding

The snippet below uses only the Python standard library. It demonstrates how to:

- Generate **16 random salt bytes** with `secrets.token_bytes`.
- Encode as **unpadded Base64url**.
- Decode while checking **alphabet, length, and canonical form**.
- Distinguish **16 original bytes** from **22 ASCII characters** after encoding.

```python
import base64
import binascii
import re
import secrets

SALT_SIZE = 16
MAX_ENCODED_CHARS = 128


def b64url_encode_nopad(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def b64url_decode_canonical(text: str, expected_size: int) -> bytes:
    # Reject whitespace, padding, +, or /.
    if not isinstance(text, str):
        raise ValueError("Expected an encoded text value")
    if len(text) > MAX_ENCODED_CHARS:
        raise ValueError("Encoded input too large")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ValueError("Invalid Base64url alphabet")

    padded = text + "=" * ((-len(text)) % 4)
    try:
        decoded = base64.b64decode(
            padded, altchars=b"-_", validate=True
        )
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Malformed Base64url") from exc

    if len(decoded) != expected_size:
        raise ValueError("Wrong decoded byte length")

    # Prevent multiple non-canonical strings from decoding to the same value.
    if b64url_encode_nopad(decoded) != text:
        raise ValueError("Non-canonical Base64url representation")

    return decoded


salt = secrets.token_bytes(SALT_SIZE)
encoded = b64url_encode_nopad(salt)
restored = b64url_decode_canonical(encoded, SALT_SIZE)

assert len(salt) == 16
assert len(encoded) == 22  # Characters, not extra bytes of entropy
assert restored == salt
```

### Why check canonical form?

In some Base64 decoders, unused padding bits or writing with/without `=` may be handled loosely. If a system accepts multiple distinct strings representing the same data, comparisons, auditing, fingerprinting, or record normalization can become inconsistent.

In the example, after decoding, it **re-encodes under the declared rule** and compares against the input string. Non-conforming spellings are rejected rather than automatically “fixed”. This is especially helpful in a new schema requiring consistent data formatting. When reading legacy data, first verify the exact old format to convert under control.

**Illustration limits:** `MAX_ENCODED_CHARS` is a simple guardrail. A real system should set exact per-field lengths per scheme, cap total record size, and handle parser errors separately. Do not use this custom snippet to parse Argon2id PHC strings or bcrypt formats.

## 8. Python: creating and verifying a PBKDF2 verifier with encoded salt

This example shows the **password passed into PBKDF2 alongside salt bytes**, while the Base64url string is used only for storage. We use PBKDF2-HMAC-SHA-256 because the standard library includes `hashlib.pbkdf2_hmac`, not because it is always the best choice for new systems. Where suitable libraries are available, **Argon2id is generally preferred** for its memory-hard properties.

The iteration count in the example illustrates only a **versioned policy**; it is neither a recommended threshold nor a compliance claim.

```python
from dataclasses import dataclass
import hashlib
import hmac
import secrets

# Reuses b64url_encode_nopad/b64url_decode_canonical from the previous example.
POLICY = "pbkdf2-sha256-example-v1"
ITERATIONS = 450_000  # Illustrative only; benchmark/check actual policy
SALT_SIZE = 16
DIGEST_SIZE = 32
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class Verifier:
    policy: str
    iterations: int
    salt_b64url: str
    digest_b64url: str


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Password must be a string")
    # Illustrative policy: raw UTF-8, no automatic trim/normalize.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input too long")
    return raw


def derive(password: str, salt_bytes: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt_bytes,
        ITERATIONS,
        dklen=DIGEST_SIZE,
    )


def register(password: str) -> Verifier:
    salt_bytes = secrets.token_bytes(SALT_SIZE)
    digest_bytes = derive(password, salt_bytes)
    return Verifier(
        policy=POLICY,
        iterations=ITERATIONS,
        salt_b64url=b64url_encode_nopad(salt_bytes),
        digest_b64url=b64url_encode_nopad(digest_bytes),
    )


def verify(candidate: str, record: Verifier) -> bool:
    # Do not accept arbitrary work factors from the record.
    if record.policy != POLICY or record.iterations != ITERATIONS:
        raise ValueError("Unsupported verifier policy")

    salt_bytes = b64url_decode_canonical(
        record.salt_b64url, SALT_SIZE
    )
    expected = b64url_decode_canonical(
        record.digest_b64url, DIGEST_SIZE
    )
    actual = derive(candidate, salt_bytes)
    return hmac.compare_digest(actual, expected)


record = register("Passphrase ví dụ bằng tiếng Việt")
assert verify("Passphrase ví dụ bằng tiếng Việt", record)
assert not verify("Mật khẩu khác", record)
```

This snippet is an **example combined with the encode/decode helpers in section 7**, not two standalone runnable files unless you include those helpers. The `Verifier` record must be structured-serialized on save; never write plaintext passwords to the DB or logs. In production, parsing, validation, task limits, and backend errors must be thoroughly handled. Do not mask data-corruption errors as mere wrong passwords; external responses should still use non-revealing authentication messages.

If policy changes from `450_000` to another iteration count or from PBKDF2 to Argon2id, the system **must verify old records under the old policy first**, then rehash from the newly entered password with a new salt and new parameters. Never apply the new iteration count directly to verify an old digest.

## 9. With Argon2id, let the library handle salt encoding

With `argon2-cffi`, the `PasswordHasher` API provides hashing and verification over encoded strings. The library handles salt generation, parameter storage, and encoding in its supported format:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, example for load testing
    time_cost=3,
    parallelism=1,
)

stored_hash = hasher.hash("Mật khẩu Unicode ví dụ")

try:
    valid = hasher.verify(stored_hash, "Mật khẩu Unicode ví dụ")
except (InvalidHashError, VerificationError):
    valid = False

assert valid

# If current cost policy differs from the cost in stored_hash,
# propose rehash ONLY AFTER valid verification.
if valid and hasher.check_needs_rehash(stored_hash):
    new_stored_hash = hasher.hash("Mật khẩu Unicode ví dụ")
    # Real apps perform conditional DB update matching the old hash.
```

**Note:** the snippet uses a mock password for illustration; do not print hash values or store passwords in production code. `m/t/p` parameters must be benchmarked under actual load and resources. In particular, an Argon2id call using 64 MiB per configuration can create substantial memory pressure when many verifications run concurrently.

### Why avoid manually parsing PHC to “extract the salt”?

Each format can have different rules for field positions, parameter ordering, character alphabets, padding, and versions. Manual parsing easily leads to:

- Decoding as Base64url when the format requires another variant.
- Ignoring legacy `m/t/p` parameters and verifying with the wrong cost.
- Splitting `$` characters incorrectly or mishandling bcrypt's merged salt-and-hash format.
- Accepting non-canonical data or overly long strings causing excess memory use.
- Missing upgrade mechanisms and library compatibility.

Unless you have special data conversion needs, **storing the verbatim `hash()` output, verifying via `verify()`, and upgrading via `check_needs_rehash()`** is the simpler path with far less encoding risk.

## 10. Migration: changing encoding without changing the salt

Suppose a legacy DB stores `salt_hex`, while a new schema wants `salt_b64url`. This is a **representation** change, not an algorithm or password change.

The proper procedure is:

1. Determine the legacy format and salt length, decoding **hex → bytes**.
2. Verify the byte count matches the legacy scheme.
3. Encode **those exact bytes → Base64url** per the new rule.
4. Store the new format version alongside the original KDF parameters/digest, if the protocol allows.
5. Verify on a test batch of records that **decoding both representations yields identical bytes**, and verification behavior is unchanged.

```python
import base64

old_salt_hex = "8e4a02b1762df930ac056cd8137be249"
salt_bytes = bytes.fromhex(old_salt_hex)
new_salt_b64url = (
    base64.urlsafe_b64encode(salt_bytes).rstrip(b"=").decode("ascii")
)

assert len(salt_bytes) == 16
assert b64url_decode_canonical(new_salt_b64url, 16) == salt_bytes
```

The snippet above reuses `b64url_decode_canonical` from section 7 to test the round-trip.

If you only change the salt encoding while **preserving the exact bytes, KDF, parameters, password input, and digest**, verification can continue succeeding **without needing the plaintext password**. However, if you actually replace the salt bytes or alter password handling, the KDF output will differ; you must recreate the verifier **from the user-entered password after valid verification**, or require a password reset.

### Migration plan on a live system

- Define `format_version` or `scheme` clearly so the backend recognizes both new and old records during the transition.
- Deploy readers supporting both old and new formats before writing new data; prevent one login replica from failing to understand a format just written by another replica.
- Convert records in verified batches; log success/failure counts without unnecessarily logging salts, digests, or passwords.
- Use conditional updates keyed on version or prior data to avoid overwriting concurrent password changes.
- Protect historical backups; older backups may still use the old schema and need corresponding restore/verifier support.
- Keep a secure password reset path for records that cannot be reliably verified or converted.

## 11. Common salt encoding mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `username.encode()` as salt | Salt is predictable and can collide or lack randomness | Generate per record via CSPRNG |
| Using the **UTF-8 Base64 string** as salt instead of decoding | Bytes fed to KDF differ from original bytes; verification fails or format mismatches | Decode Base64 to bytes before KDF |
| Reading hex with `.encode("utf-8")` instead of `bytes.fromhex()` | Increases length and alters salt content | Decode according to the representation |
| Treating Base64url and PHC Base64 as identical | Confuses `-`/`_` with `+`/`/` or padding rules | Follow exact format/library spec |
| Using standard Base64 to hand-craft bcrypt strings | bcrypt uses a custom Base64 variant | Let the bcrypt library create/verify strings |
| Treating encoded char count as entropy bytes | Misjudges length and randomness source | Measure `len(decoded_bytes)` and confirm CSPRNG |
| Adding/removing `=`, calling `trim`, or lowercasing | Creates non-canonical strings or breaks format | Version conventions; encode/decode consistently |
| Using too-short `VARCHAR` causing silent truncation | Salt or verifier loses data; login fails | Pick proper column types/sizes, reject oversize inputs |
| Accepting unbounded salt text | Can waste CPU/RAM during decode or parsing | Validate scheme and input length before decoding |
| Trusting KDF parameters from an invalid record directly | Tampered records can trigger high costs causing DoS | Bound allowed algorithms, versions, and costs |
| Using empty or new salt on decode failure | Alters verification outcome and hides data errors | Reject malformed records, investigate or reset password |
| Changing salt bytes in migration while keeping the digest | Cannot verify the same password under the old formula | Re-encode the exact same bytes; changing salt requires rehashing |
| Logging full encoded verifiers for debugging | Expands leak surface for offline cracking | Log only sanitized metadata and error codes |

## 12. End-to-end testing for salt encoding

Beyond unit-testing encode/decode functions, verify the complete registration, login, upgrade, and recovery lifecycle:

| Test case | Expected result |
| --- | --- |
| Generate 16-byte salt and Base64url encode/decode | Returns **exact original 16 bytes** |
| Register twice with the same password | Hashes differ because the library generates unique salts |
| Decode salt with wrong function or use UTF-8 text as salt | Test suite catches non-equivalent results |
| Case altered inside Base64 | Parser rejects or verification fails; never auto-corrects |
| Non-canonical padding or out-of-alphabet characters | Parser rejects in a controlled manner |
| Decoded salt has too few or too many bytes | Rejected before invoking the KDF |
| Metadata demands excessive cost or unknown version | Rejected/logged as data error; never executes arbitrary KDF |
| Unicode password with accents on registration and login | Consistent Unicode/UTF-8 policy, stable verification |
| Convert hex salt to Base64url keeping exact bytes | Legacy verifier still verifies under the new format |
| Rehash from old Argon2id cost to new cost | New salt and new hash appear only after valid verification |
| DB restored from backup with old format | Reader recognizes old format and verifies via stored metadata |
| Two replicas running different app versions during rollout | Both understand permitted formats or rollout is staged to avoid errors |

### Property-based testing rather than a few fixed examples

For every random byte salt generated in a test environment, verify the property:

```text
decode(encode(salt_bytes)) == salt_bytes
```

Test with `0x00`, `0xff`, high-bit bytes, and sequences with many `0x00` bytes to avoid assuming salts are valid UTF-8 text. Also test malformed strings such as spaces, padding when prohibited, or `+` in unpadded Base64url.

Unicode tests for **passwords** are a separate test group: salt bytes do not need Unicode normalization; Unicode passwords must be converted to bytes using the exact policy applied at hash creation, such as raw UTF-8 or NFC followed by UTF-8.

## 13. Practical scenarios

### Scenario A — 22-character salt string

A record has a 22-character unpadded Base64url salt. A developer concludes the salt contains **22 random bytes**.

**Question:** Is this conclusion correct?

**Suggested answer:** No. Under this encoding, 22 characters typically represent **16 bytes** of salt. Always decode per format and check the byte length rather than inferring entropy from outer string length.

### Scenario B — Using the salt text by mistake

The registration flow calls the KDF with `salt_bytes`, while the login flow reads the hex string from the DB and calls `salt_hex.encode("utf-8")` before verifying.

**Question:** Why can users not log in even with the right password?

**Suggested answer:** The login flow is passing the bytes of the **hex characters**, not the original salt bytes. Call `bytes.fromhex(salt_hex)` to recover the exact original salt.

### Scenario C — Extracting bcrypt salt with standard Base64

An engineering team wants to move bcrypt's 16-byte salt into a separate column. They take the 22 characters from the bcrypt string, decode them with standard Base64url, and reuse them when creating new hashes.

**Question:** What is wrong here?

**Suggested answer:** bcrypt has its own Base64 rules. Never assume those 22 characters are standard Base64url; use library functions or a converter tested against the bcrypt specification, and ideally keep storing and verifying the complete bcrypt string intact for legacy accounts.

### Scenario D — Converting hex to Base64url

An old system stores salts in hex alongside PBKDF2 digests, and the new system requires Base64url. Operations wants to generate fresh random salts for every record while keeping existing digests.

**Question:** Will verification still work?

**Suggested answer:** No. Changing the salt bytes alters the KDF output. If only changing the encoding, decode hex to bytes and re-encode the **exact same bytes** as Base64url. If fresh salts are desired, compute new verifiers from validly verified passwords.

### Scenario E — Properly salted hashes with weak passwords

A backup contains tens of thousands of Argon2id hashes with unique random salts, full PHC strings, and benchmarked parameters. Several accounts are still compromised because they used very common passwords.

**Question:** Was the salt encoding insecure?

**Suggested answer:** Not necessarily. Salt encoding only stores the salt; it does not prevent attackers from testing common passwords. Address password strength, MFA, backup security, and login flow controls, while maintaining Argon2id with appropriate costs.

## 14. Schema and code review checklist

1. **Salt source:** CSPRNG, a fresh salt per password verifier creation; never derive directly from user attributes.
2. **Clear units:** know the salt **byte** count after decoding, never infer from hex/Base64 string length.
3. **Single encoding convention per scheme:** hex, Base64, Base64url, PHC, or bcrypt; explicitly document alphabet/padding.
4. **Prefer library APIs:** when self-describing verifier strings exist, store verbatim and call `verify` instead of custom parsing.
5. **If storing a custom format:** record algorithm, version, cost, salt, digest, and Unicode password handling version if needed.
6. **Never mutate encoded data:** no trim/casefold, no Unicode normalization, no silent truncation, and no wrong collations.
7. **Strict parser:** enforce size limits, alphabet checks, canonical encoding, byte length, and malformed-data rejection.
8. **KDF guardrails:** validate algorithm and parameters prior to execution; cap RAM, CPU, and concurrency.
9. **Safe migration:** change encoding while keeping salt bytes identical; if changing salt bytes, rehash from a valid password.
10. **Protect DB/backups:** salts need not be secret, but password verifiers are sensitive data requiring least-privilege access control.
11. **Test recovery:** verify old records read from backups; maintain a password reset path if data or formats cannot be safely recovered.
12. **Review the full security model:** combine unique salts with properly configured Argon2id/scrypt/bcrypt/PBKDF2, strong passwords, MFA, and anomaly monitoring.

**Salt encoding is a data-preservation commitment, not a secret encryption layer.** Whether choosing hex, Base64, or Argon2id/bcrypt self-describing formats, what matters is **always feeding the exact original salt bytes back into the verification algorithm with the exact parameters and input rules used when creating the hash**. To reduce errors, prefer letting the password hashing library handle salt generation, storage format, and verification; if forced to design a custom schema, version it, bound inputs, enforce canonical encoding, and test migration/restore paths end to end.
