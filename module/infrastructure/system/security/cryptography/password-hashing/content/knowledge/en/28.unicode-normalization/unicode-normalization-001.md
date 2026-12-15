# Unicode in Passwords: From Visible Characters to Bytes for Password Hashing

**Chapter:** Unicode and Normalization  
**Topic:** Unicode in Passwords  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **glyph, code point, grapheme cluster, Unicode string, and UTF-8 bytes** during password verification.
2. Explain why two passwords that **look the same** can have different bytes and cause Argon2id/bcrypt/scrypt/PBKDF2 to return a mismatch.
3. Distinguish **NFC/NFD** from **NFKC/NFKD**, as well as non-normalization transformations such as lowercase, casefold, trim, and diacritic removal.
4. Design a **versioned password input profile**, applied identically across registration, login, password change, and password reset.
5. Recognize the consequences of Unicode for **byte limits**, especially **bcrypt's 72-byte threshold**, and avoid silent password truncation.
6. Plan an upgrade from a legacy Unicode policy without guessing all variants, downgrading algorithms, or overwriting newer credentials.
7. Practice in Python with `unicodedata`, UTF-8, Argon2id, and Unicode test suites using synthetic data.

## 1. Passwords in the UI Are Text; KDFs Process Bytes

Users may type passwords containing Vietnamese letters, emojis, spaces, tone marks, or characters from multiple scripts:

~~~text
Mật-khẩu-của-tôi-2026!
Một passphrase có dấu và 🔐
Café-rất-dài
~~~

In the UI, that is a **text string**. At the cryptographic layer, password hashing algorithms operate on **byte sequences** or on inputs converted into bytes by the library.

The path can be described as follows:

~~~text
User types characters
        ↓
Unicode string in application
        ↓
Normalization rule (if selected by policy)
        ↓
UTF-8 encoding → byte sequence
        ↓
Argon2id / bcrypt / scrypt / PBKDF2
        ↓
Password verifier + salt + work factor + metadata
~~~

Therefore, a necessary condition to verify an old password is to reproduce **the exact input bytes used when the hash was created**, according to the historical input policy of that record.

Password hashing differs from standard encryption: you cannot decrypt a password verifier to recover the original password and fix Unicode retroactively. If an old record cannot be verified under a known profile, an authenticated recovery path must be used instead of inventing another transformation.

### Example: Two Ways to Write the Letter é

~~~text
Form A: U+00E9             → "é"              → UTF-8: C3 A9
Form B: U+0065 + U+0301    → "e" + acute mark → UTF-8: 65 CC 81

Users usually see the same letter.
But the code point sequence differs and the bytes differ.
~~~

If an application hashes raw UTF-8 bytes directly, the two representations become **two different password inputs**. If the system consistently applies NFC before UTF-8, they become the same KDF input.

**The KDF does not inherently understand "accented characters."** Neither Argon2id nor PBKDF2 knows whether the user typed Vietnamese or French; they only process bytes.

## 2. Distinguishing Code Point, Glyph, Grapheme, and Encoding

| Term | Brief Explanation | Consequence for Password Handling |
| --- | --- | --- |
| **Glyph** | Character shape drawn by font/rendering | Two different strings can look very similar |
| **Unicode code point** | Code such as U+00E9, U+0301, or U+1F510 | One visible character may use multiple code points |
| **Grapheme cluster** | Unit of text a human usually perceives as one character | ZWJ emojis and combining marks can consist of multiple code points |
| **UTF-8 encoding** | Turns code points into a byte sequence of 1 to 4 bytes per code point | Password KDF operates on the encoding output |
| **UTF-16 code unit** | Storage unit in environments such as JavaScript | JS `string.length` is neither the glyph count nor the UTF-8 byte count |
| **Normalization** | Transforms text according to Unicode standard forms | Defines which representations are considered equivalent |

Memorable examples:

| Example | Code Point Count | UTF-8 Bytes | Notes |
| --- | ---: | ---: | --- |
| ASCII letter A | 1 | 1 | Simple case |
| Precomposed é | 1 | 2 | U+00E9 |
| e + combining acute accent | 2 | 3 | U+0065 U+0301 |
| A lock emoji 🔐 | 1 | 4 | JavaScript typically counts 2 UTF-16 code units |
| Emoji 👩‍💻 | 3 | 11 | Contains ZWJ, usually displayed as one symbol |

A UI that counts **8 characters** is not by default equivalent to **8 bytes**. For Unicode passwords, the code point count, grapheme cluster count, UTF-16 code unit count, and byte count can all differ.

**Do not use representation length as a direct measure of strength.** An emoji consuming many bytes does not automatically make a password hard to guess. Repeated or common passwords can still be guessed via dictionaries.

### JavaScript and Python Specifics

In Python 3, `len(str)` usually counts code points. In JavaScript, the `length` property counts UTF-16 code units. For characters outside the Basic Multilingual Plane such as 🔐, the two environments may return different numbers even though the user sees a single character.

If the frontend rejects a "64-character password" using JS `length` while the backend uses UTF-8 bytes, users may encounter different behavior between web and mobile. **The backend must define and enforce the final policy**, independent of how the frontend counts characters.

## 3. Unicode Normalization: NFC, NFD, NFKC, NFKD

Unicode supports multiple ways to represent accented characters. The most important distinction is **canonical equivalence** vs. **compatibility equivalence**.

| Form | Full Name | Practical Meaning |
| --- | --- | --- |
| **NFC** | Normalization Form C | Canonical decomposition followed by composition into precomposed characters when possible |
| **NFD** | Normalization Form D | Canonical decomposition into base characters and combining marks |
| **NFKC** | Normalization Form KC | Also resolves compatibility equivalence, then composes |
| **NFKD** | Normalization Form KD | Canonical and compatibility decomposition without composition |

For é:

~~~text
NFC("e" + U+0301) = "é"
NFD("é")          = "e" + U+0301
~~~

Both NFC and NFD transform two **canonically equivalent** strings into the same representation when applied consistently. For passwords using stable UTF-8, an application typically chooses **one** form for both create and verify.

### NFKC Can Merge More Strings Than NFC

~~~text
NFKC("Ａ") = "A"   # Fullwidth Latin A → ASCII A
NFKC("①") = "1"   # Circled digit → digit 1
NFKC("ﬁ") = "fi"  # Ligature → two Latin letters
~~~

NFKC is useful for certain types of text, but it can make **passwords that users consider different become the same secret**. Therefore, do not replace NFC with NFKC simply because "NFKC cleans up more." You must evaluate changes to the accepted password space, UX, privacy, and legacy verification compatibility.

### Normalization Is Not Spell-Checking

The following operations are **not** equivalent to NFC:

- Automatically converting uppercase to lowercase.
- Calling `casefold` to treat different letter cases as identical.
- Stripping tone marks or removing Vietnamese diacritics.
- Automatically trimming leading/trailing whitespace or collapsing multiple spaces.
- Replacing visually similar characters across different scripts.
- Removing all zero-width characters or variation selectors.

For example, NFC does not turn "Mật khẩu" into "mat khau", nor does it change "PassWord" into "password". Those are modifications to **secret content**, not canonical normalization.

**Core rule:** passwords must be preserved unchanged outside the transformations published and consistently applied by the input profile. Do not secretly alter passwords to "help the user."

## 4. Why Is Vietnamese Unicode Especially Prone to Confusion?

Vietnamese has modified vowels and tone marks, such as ă, â, ê, ô, ơ, ư and the acute, grave, hook above, tilde, and dot below marks.

A character like ậ can be represented by a precomposed character or by code points consisting of a base letter and combining marks. Input methods, IMEs, text pasted from documents, chat apps, mobile devices, and the handling logic of certain systems can produce different code point sequences.

Example illustrating a failure flow:

~~~text
Registration:
  User enters an accented character in decomposed form
  → hash raw UTF-8, store Argon2id verifier

Login:
  User enters a visually identical character
  → client/server converts to NFC
  → UTF-8 bytes differ from stored record
  → verification fails

The user sees what looks like the right password, yet it is rejected.
~~~

There is no need to conclude which keyboard is "wrong." What needs fixing is an **inconsistent input processing contract across flows**.

Conversely, there are cases where a user **intentionally** uses two different Unicode strings as two distinct passwords. When a system chooses NFC/NFKC, some strings become equivalent by policy. That is a design decision that must be reflected in the versioned input profile.

## 5. Choosing a Versioned Password Input Profile

A system should describe how password text is converted to bytes using an **input profile**:

~~~text
Example profile:
  id                 = utf8-nfc-v1
  input              = Unicode text from valid UTF-8 request
  normalization      = NFC
  case_change        = none
  trim               = none
  accent_removal     = none
  encoding           = UTF-8 strict
  length_policy      = post-normalization, application-defined
  stored_with_hash   = profile ID or versioned contract
~~~

A legacy profile might be:

~~~text
id                 = utf8-raw-v0
normalization      = none
encoding           = UTF-8 strict
~~~

This is an example of **design**; there is no requirement that every project support both. If a system has had a single profile from the start, fewer variants are easier to defend.

### Two Independent Versions

In an Argon2id record:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

The value `v=19` indicates the Argon2 algorithm version; the `m/t/p` fields describe the work factor. It **does not reveal** whether the password was encoded as raw UTF-8 or via NFC.

Therefore:

- **KDF scheme/version:** Argon2id, bcrypt, scrypt, PBKDF2, cost parameters, salt.
- **Input profile/version:** rule converting a Unicode string into password bytes.
- **Credential version:** state version number used to prevent overwrites/races during password changes or rehashes.

Do not infer the normalization profile from the hash prefix, salt length, or iteration count. If legacy data lacks a profile, investigate its exact provenance.

## 6. A Consistent Registration and Verification Pipeline

~~~mermaid
flowchart TD
    A["Receive password text over protected API"] --> B["Strictly decode UTF-8 request"]
    B --> C["Cap raw input and request size"]
    C --> D["Select server-side input profile"]
    D --> E["Apply NFC if specified by profile"]
    E --> F["Consistently UTF-8 encode"]
    F --> G["Check byte length and password policy"]
    G --> H{"Create or verify?"}
    H -->|Create new| I["Argon2id + new random salt + work factor"]
    H -->|Verify| J["Validate record format/cost; KDF verify"]
    I --> K["Store hash and input profile"]
    J --> L{"Password match?"}
    L -->|No| M["Generic response, rate limit"]
    L -->|Yes| N["MFA, risk checks, session; consider rehash"]
~~~

### Points That Must Not Be Misplaced

1. **Decoding must be deterministic:** do not guess Latin-1 or another encoding when UTF-8 is invalid.
2. **Cap raw input before normalization:** prevent huge inputs from exhausting CPU/RAM during text processing.
3. **The server decides the input profile:** do not accept a client-chosen profile to open extra verification paths.
4. **Normalize before the KDF:** do not normalize an encoded PHC/bcrypt hash after it has been generated.
5. **No silent trimming/lowercasing:** those alter the secret outside the profile.
6. **Validate the record before the KDF:** malformed cost metadata can cause DoS even with valid Unicode.
7. **Complete authentication:** a matching password alone does not warrant issuing a session if MFA and risk policies still apply.

### Four Paths Must Use the Same Policy

- Registering a new password.
- Logging in with an existing password.
- Changing the password within an authenticated session.
- Resetting/setting a new password via a recovery flow.

A common bug is web registration using NFC, while mobile password reset uses raw or NFKC. After reset, one client can log in while the other fails. Use **a single backend password input adapter**, sharing logic and test fixtures.

## 7. The Frontend Is Not the Source of Truth for Normalization

Browsers and mobile apps may:

- Use different Vietnamese keyboards, IMEs, autocorrect, or copy/paste.
- Submit strings via JSON, HTML forms, native SDKs, or password managers.
- Count length in UTF-16 code units instead of UTF-8 bytes.
- Normalize automatically as the user types or only on submit.
- Have different Unicode databases/runtimes.

The server cannot assume every client has already normalized. Even if the frontend uses NFC, the backend should still apply the profile via centralized logic; NFC is idempotent for the same valid data.

**Do not secretly apply NFKC on the client while the server uses raw/NFC.** If the client strips accents or trims whitespace, the server cannot recover what the user typed, and password reset/login from another client will fail.

### Friendly UX Without Altering the Password

Users should be allowed to:

- Use a password manager.
- Show/hide the password on a controlled device.
- Enter long passphrases containing Unicode if policy allows.
- Receive a generic error message, accompanied by guidance to check keyboard layout/input method when login fails.
- Recover the account through an authenticated flow if the password cannot be reproduced.

There is no need to display hash bytes or messages like "you are entering decomposed form," because leaking partial characteristics of a password may conflict with anti-disclosure principles and confuse users.

## 8. Length: Code Points Are Not UTF-8 Bytes

A short example:

~~~python
text = "é"
decomposed = "e\u0301"

print(len(text))                       # 1 code point
print(len(decomposed))                 # 2 code points
print(len(text.encode("utf-8")))       # 2 bytes
print(len(decomposed.encode("utf-8"))) # 3 bytes
~~~

If the profile uses NFC, these two strings yield the same UTF-8 bytes after normalization. However, **the pre-normalization request cap** and **the post-normalization byte cap** still serve two distinct roles.

A system may define:

1. **HTTP body/raw input cap:** prevents megabytes of characters from being abused.
2. **Text processing budget:** prevents thousands of combining marks or huge inputs from consuming resources.
3. **Password length policy:** satisfies usability requirements and prevents overly short passwords, with a clearly defined unit of measurement.
4. **Post-normalization byte cap:** fits KDF library constraints without silent truncation.
5. **KDF concurrency cap:** limits system-wide RAM/CPU independently of password length.

Do not set a 20-byte maximum just because you want "20 characters": accented letters or emojis can use multiple bytes. At the same time, do not treat a high byte count as proof of high password entropy.

### Strictly Avoid Silent Password Truncation

The following is an **anti-pattern**; do not use it:

~~~python
# WRONG: can slice mid-UTF-8 code point and drop the suffix.
password_bytes = password.encode("utf-8")[:72]
~~~

If input exceeds library or policy limits, **reject clearly and safely** instead of slicing bytes, code points, or graphemes. When the backend processes input with consistent normalization and encoding, user-supplied data must be kept intact within profile bounds.

## 9. Bcrypt Has a Historical 72-Byte Limit

Bcrypt is a case requiring special caution. Many historical implementations use only the **first 72 bytes** of input; some newer libraries reject longer inputs rather than truncating.

| Synthetic Password | Estimated UTF-8 | Key Takeaway |
| --- | ---: | --- |
| 72 ASCII `a` chars | 72 bytes | Right at the threshold |
| 36 `é` chars (NFC) | 72 bytes | Only 36 code points |
| 24 🔐 emojis | 96 bytes | Exceeds 72 bytes |
| Many combining marks | Representation-dependent | Raw bytes differ from NFC bytes |

If a legacy system stored bcrypt using a library that **silently truncated input**, two passwords sharing the first 72 bytes but differing in the suffix could be treated as the same password.

**Do not change the password input handling and hope bcrypt handles Unicode on its own.** Legacy policy may involve normalization, UTF-8, and byte limits; all affect the verification path.

### Dangerous Migration Path

Suppose a user enters a 100-byte passphrase to log in against a legacy bcrypt verifier and the library reports a match after checking only the first 72 bytes. The candidate's suffix **has not been proven to be the original secret**.

If you automatically hash the full 100 bytes into Argon2id as an upgrade, the application may replace the credential based on an unverified portion. You must evaluate legacy library behavior and use **step-up / secure password reset** rather than auto-upgrading this case.

Some systems pre-hash before bcrypt to handle long strings. **Do not invent an ad-hoc pre-hashing scheme**; you must define the exact scheme, encoding, format, version, and compatibility with legacy systems. For greenfield designs with a choice, Argon2id/scrypt are generally better suited for long Unicode passphrases.

## 10. Impact on Argon2id, scrypt, and PBKDF2

Unicode does not change the nature of password KDFs. These algorithms perform expensive computation over a byte sequence together with a salt and parameters.

| KDF | Parameters Stored per Record | Unicode Relevance |
| --- | --- | --- |
| Argon2id | PHC: version, m/t/p, salt, digest | Must use exact bytes per input profile |
| bcrypt | Prefix, cost, salt/hash | Watch out for 72-byte legacy behavior |
| scrypt | N/r/p, salt, dkLen | UTF-8 bytes normalized per profile |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen | Do not change encoding/PRF when verifying old records |

If an application raises Argon2id's work factor from `m=32768` to `m=65536`, that is a **KDF migration**. If it switches from raw UTF-8 to NFC UTF-8, that is an **input profile migration**. Both can be executed at the same time when generating a new hash, but **both changes** must be controlled and recorded.

**Password hashing must remain one-way.** Do not decrypt a password hash to "change normalization." When only a password verifier exists without plaintext, you cannot recompute the verifier under a new profile. You need a freshly verified password or a valid reset.

## 11. Python Practice: Unicode Representations and Normalization

The following snippet processes only **synthetic data** to demonstrate code points and UTF-8 bytes.

~~~python
import unicodedata

composed = "\u00e9"     # é, U+00E9
decomposed = "e\u0301"  # e + COMBINING ACUTE ACCENT

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")

print([f"U+{ord(ch):04X}" for ch in composed])
print([f"U+{ord(ch):04X}" for ch in decomposed])
print(composed.encode("utf-8").hex())    # c3a9
print(decomposed.encode("utf-8").hex())  # 65cc81

# NFC brings canonically equivalent strings to a single representation.
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)

# NFD also brings them to a canonical decomposition.
assert unicodedata.normalize("NFD", composed) == decomposed

# Compatibility mapping differs from canonical normalization.
assert unicodedata.normalize("NFC", "Ａ") == "Ａ"
assert unicodedata.normalize("NFKC", "Ａ") == "A"
assert unicodedata.normalize("NFKC", "①") == "1"

# NFC is not lowercase, diacritic stripping, or trimming.
assert unicodedata.normalize("NFC", "PassWord") == "PassWord"
assert unicodedata.normalize("NFC", " Mật khẩu ") == " Mật khẩu "
~~~

Expected output:

~~~text
"é"          UTF-8 = c3a9
"e\u0301"    UTF-8 = 65cc81

NFC("é") == NFC("e\u0301")
NFKC("Ａ") == "A"
NFC("Ａ") != "A"
~~~

These examples must never be used to log real password bytes. In production, **never log plaintext or normalized passwords**, even when investigating Unicode bugs.

## 12. Python Example: Versioned Input Profile Combined with Argon2id

This example intentionally **keeps the profile separate from the PHC hash**. It uses the `argon2-cffi` library and two illustrative profiles: raw UTF-8 for legacy, NFC UTF-8 for new hashes.

~~~python
# Install argon2-cffi in the project environment.
import unicodedata
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

CURRENT_PROFILE = "utf8-nfc-v1"
LEGACY_PROFILE = "utf8-raw-v0"

# The caps below are only examples for a specific application;
# they are not universal standards for password length.
MAX_RAW_INPUT_BYTES = 4096
MAX_KDF_INPUT_BYTES = 4096

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # 64 MiB, needs benchmarking
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

@dataclass(frozen=True)
class Credential:
    phc_hash: str
    input_profile: str

def password_to_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Password must be Unicode text")

    # Do not lower/trim/casefold.
    raw = password.encode("utf-8", errors="strict")
    if len(raw) > MAX_RAW_INPUT_BYTES:
        raise ValueError("Raw password input too large")

    if profile == CURRENT_PROFILE:
        processed = unicodedata.normalize("NFC", password)
    elif profile == LEGACY_PROFILE:
        processed = password
    else:
        raise ValueError("Unsupported password input profile")

    encoded = processed.encode("utf-8", errors="strict")
    if len(encoded) > MAX_KDF_INPUT_BYTES:
        raise ValueError("KDF password input too large")

    return encoded

def hash_new_password(password: str) -> Credential:
    encoded = password_to_bytes(password, CURRENT_PROFILE)
    # The library generates a new random salt.
    return Credential(
        phc_hash=hasher.hash(encoded),
        input_profile=CURRENT_PROFILE,
    )

def verify_password(record: Credential, password: str) -> bool:
    encoded = password_to_bytes(password, record.input_profile)

    # Production code also needs to validate PHC format, version,
    # and resource bounds before calling the KDF.
    try:
        return hasher.verify(record.phc_hash, encoded)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Format/metadata errors differ from a wrong password.
        raise RuntimeError("Verifier record invalid") from exc

composed = "\u00e9"
decomposed = "e\u0301"

# New hashes use NFC: both canonically equivalent forms match.
current = hash_new_password(composed)
assert verify_password(current, composed)
assert verify_password(current, decomposed)

# Legacy raw hashes: must reproduce the exact historical bytes.
legacy = Credential(
    phc_hash=hasher.hash(
        password_to_bytes(decomposed, LEGACY_PROFILE)
    ),
    input_profile=LEGACY_PROFILE,
)
assert verify_password(legacy, decomposed)
assert not verify_password(legacy, composed)
~~~

### Takeaways from the Code

- **Server-side input profile:** the stored record dictates the profile used to verify; the client must not send an arbitrary profile name as a bypass path.
- **NFC before encoding:** two canonically equivalent representations are mapped to the same UTF-8 bytes.
- **Keep legacy raw separate:** do not arbitrarily normalize old hashes hoping they will verify.
- **Independent salt:** the library generates a fresh salt for each new hash without storing the original password.
- **Argon2id output:** PHC stores the algorithm version and cost, not the Unicode profile.
- **Do not mask errors:** corrupted records need separate telemetry, not three fallback normalization attempts.

This example is **not yet a production auth service**: it does not implement PHC metadata parsing/validation, KDF concurrency, rate limiting, MFA, pepper, CSRF, session management, network error handling, or DB write race handling. Those components remain mandatory in a full login flow.

## 13. What Metadata Should Be Stored for a Password Verifier?

An illustrative schema:

~~~json
{
  "account_id": "user-example-42",
  "password_input_profile": "utf8-nfc-v1",
  "password_scheme": "argon2id",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>",
  "credential_version": 7
}
~~~

This is merely an illustrative record with placeholders for salt/digest.

| Field | Purpose |
| --- | --- |
| `password_input_profile` | Rule converting Unicode string into bytes |
| `password_scheme` | Server-allowlisted algorithm/verifier dispatch |
| `password_hash` | Salted verifier with KDF cost |
| `credential_version` | Prevents races between login rehash and password change/reset |
| `account_id` | Links the record to the correct account |

For legacy bcrypt, scrypt, and PBKDF2, records may have **different formats**, yet the input profile must still be known. Do not guess the profile from hash length or algorithm prefix.

**Do not store the normalized password as an extra column.** Store only the verifier and necessary metadata. Salts are normally public, but password verifiers remain sensitive data; any pepper (if used) must be kept secret outside the DB.

## 14. Migrating from Raw UTF-8 to NFC: The Compatibility Problem

Suppose the legacy system created Argon2id from raw UTF-8:

~~~text
v0 registration:
  user enters "e" + U+0301
  raw UTF-8 = 65 CC 81
  verifier = Argon2id(65 CC 81, salt_old)

v1 login if code is changed without control:
  user enters "e" + U+0301
  NFC      = U+00E9
  UTF-8    = C3 A9
  verify against old verifier -> mismatch
~~~

Even though the user typed the same thing as before, the system changed the **definition of password input**. Therefore, you cannot simply patch a shared normalization function and deploy it across the entire database.

### A Sound Migration Plan

1. **Inventory historical data:** when hashes were created, legacy create/verify code, library/bcrypt behavior, encoding, and any transformations that may have occurred.
2. **Determine the original profile** for known records via metadata or audited mappings.
3. **Accept only approved legacy profiles**, without opening a heuristic set trying every variant.
4. When a user logs in, **verify strictly under the record's original profile**.
5. After successful verification and satisfying policy conditions, you may **generate a new hash** from the candidate under the NFC profile with a new salt and current KDF.
6. Update **hash + input profile + credential version** in a conditional transaction.
7. If the credential changed while verifying/rehashing, **do not overwrite**; handle the conflict and re-check session issuance eligibility under policy.
8. If the historical profile cannot be proven, use a **protected password reset** rather than trying raw/NFC/NFKC/lowercase in the same request.

### Why Is Compare-and-Swap Needed?

Request A logs in using an old password and is computing a new NFC hash. Concurrently, request B changes or resets the password. If A overwrites with the rehash result without checking the version, B's operation could be reverted.

~~~sql
-- Illustrative SQL.
UPDATE account_credentials
SET password_verifier = :new_argon2id_hash,
    password_input_profile = 'utf8-nfc-v1',
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_verifier;
~~~

If the statement updates **0 rows**, do not proceed with overwriting. Session issuance must also respect the latest credential/session state when required by policy.

### Migration Can Change the Accepted Password Set

Before migration, a raw profile might accept only the exact decomposed byte sequence. After migration, an NFC profile accepts both composed and decomposed canonically equivalent forms.

This is an **intentional change**, not a completely security-equivalent behavior. If NFKC is chosen, the set of collapsed strings is even broader. Product and security teams must understand and test this.

**Never rehash an old hash as though it were a password.** Password hashing is one-way; the system needs a verified candidate password or a valid reset to generate a new verifier.

## 15. Why Not Try Raw, NFC, NFKC, Then Lowercase Until One Matches?

A patch sometimes proposed:

~~~text
If Argon2id verify fails:
  try raw bytes
  try NFC bytes
  try NFKC bytes
  try lowercase bytes
  try stripping Vietnamese diacritics
  if one matches, allow login
~~~

This is a **risky blind fallback**:

- Expands the set of strings accepted as the same password.
- Multiplies KDF cost per request and invites DoS.
- Creates timing differences and hard-to-audit code paths.
- Fails to explain differing behavior across login, password change, and reset.
- Masks real schema/metadata issues and prolongs legacy existence.
- Opens the door to algorithm/version confusion if weak fast hashes are also tried.

Verify only according to the **profile bound to the record**. If it cannot be determined, design a secure recovery workflow. Do not grant access based on a "close-enough string" heuristic.

## 16. Unicode Confusables and Invisible Characters

Some letters from different writing systems look alike:

~~~text
Latin a      U+0061
Cyrillic а   U+0430

Many fonts make them hard to tell apart visually,
but they are two different code points.
~~~

NFC **does not attempt to merge all visually similar characters**. Anti-confusable tools mainly matter for **identifiers, hostnames, or display names** under certain threat models; they should not be turned into a "guess the right password" step for passwords.

Strings can also contain:

- Zero Width Joiner (ZWJ).
- Variation selectors.
- Repeated combining marks.
- Visually similar Unicode whitespace characters.
- Multi-code-point emoji sequences.

A character being hard to see does not automatically make it dangerous; many users need Unicode for passphrases. If an application forbids a set of code points due to operational requirements, **publish/define it in policy and test consistently**, rather than silently stripping it on one client.

### Usernames and Passwords Have Different Policies

Identifiers may require separate canonicalization (e.g., email domain handling, aliases, or username case policy). **Do not carry account-lookup rules directly over to passwords.** A password is a secret whose integrity must be verified under its defined profile.

## 17. Unicode and Online/Offline Defenses

Unicode normalization solves **input byte consistency**; it does not replace password protection layers.

### Offline Guessing

If the password hash DB is leaked, an adversary can run the KDF on their own hardware. Login API rate limits **do not** see these attempts. Data must be protected by:

- Argon2id with benchmarked memory/time parameters, or scrypt/bcrypt/PBKDF2 where appropriate.
- Unique randomly generated salts.
- Password policy supporting long passphrases and screening breached passwords appropriately.
- Database protection, access controls, backups, and secret manager/pepper if used.

A 100-byte UTF-8 password that is common can still be easy to guess; Unicode does not inherently add entropy.

### Online Guessing and Availability

A very long Unicode input can consume CPU/RAM during decode/normalize even **before** Argon2id runs. Protections include:

- Capping request body and raw text size before normalization.
- Checking post-normalization byte count without silent truncation.
- Rate limiting per account, source, and globally.
- Limiting concurrent KDFs and verifier record cost.
- MFA/passkeys and session controls.

Do not use an expensive password hash as a "Unicode handling mechanism": these are two separate concerns. An oversized request should be rejected **before the KDF**.

## 18. Logging, Authentication Errors, and Privacy

Diagnosing Unicode issues does not permit logging secrets.

**Do not log:**

- Raw passwords or NFC/NFKC-normalized versions.
- UTF-8 bytes, hex dumps, or code point lists of **real passwords**.
- Full password verifiers without proper operational justification and access controls.
- Peppers, MFA OTPs, recovery codes, or reset tokens.
- Request bodies of login/change/reset password endpoints in APM/tracing.

**Safer to log:** bounded internal error codes, allowlisted scheme/profile IDs, app version, corrupted verifier status (without the hash), correlation IDs, and aggregate signals that do not leak password content.

Do not reveal details such as "wrong password due to accents" or "this account uses a legacy raw profile" in login responses. Such details help attackers understand records and create enumeration differences. Return a generic failure message while still allowing users access to an authenticated reset/recovery flow.

### Timing-Safe Comparison

For self-managed PBKDF2/scrypt derived keys, use `hmac.compare_digest` when comparing two outputs of the same type/length. For Argon2id and bcrypt, use the library's verify API.

Timing-safe comparison **does not** replace normalization, and normalization **does not** make the entire endpoint constant-time. You must also examine DB lookups, rate limits, MFA, and account state.

## 19. Unicode in Passwords Test Matrix

| Case | Expected Result |
| --- | --- |
| Precomposed é vs e + U+0301 under NFC profile | Normalized to the same bytes |
| Same two strings under raw profile | Different bytes |
| Fullwidth Ａ vs ASCII A under NFC | Not merged solely because of shape |
| Fullwidth Ａ vs ASCII A under NFKC | Can become the same string |
| PassWord vs password | Not auto-lowercased/casefolded |
| Accented Vietnamese password | Diacritics not auto-stripped |
| Leading/trailing spaces | Not auto-trimmed |
| Non-BMP emoji | 4-byte UTF-8, JS length may differ |
| ZWJ emoji | Not sliced by unclear glyph boundaries |
| Latin a vs Cyrillic а | Confusables not auto-mapped |
| Many combining marks | Enforce raw and normalized input caps |
| Malformed UTF-8 input | Reject per encoding contract, do not guess Latin-1 |
| Raw input too large | Reject before normalize/KDF |
| Post-NFC bytes over limit | Reject, do not truncate |
| Legacy bcrypt exceeding 72 bytes | Handle legacy policy, do not silently truncate |
| Very large Argon2id PHC cost | Block via resource bounds before verify |
| PBKDF2 record with old iterations | Verify with exact historical cost/PRF/profile |
| Web signup and mobile login | Same profile and same result on fixtures |
| Password reset then login | Create and verify under current profile |
| Legacy raw record | Verify under raw; migrate only after verification |
| Record without reliable profile | No bulk guessing; appropriate recovery |
| Client sends `input_profile=nfkc` | Must not select server verify path |
| Rehash concurrent with password change | CAS does not overwrite newer credential |
| KDF failure / pepper KMS error | Fail closed, do not fall back to weak hash |
| Correct password without MFA | Do not issue full session |
| Logs/traces/analytics | Do not leak passwords, raw bytes, or normalized bytes |

### Additional Python Tests

~~~python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert len(composed) == 1
assert len(decomposed) == 2
assert composed.encode("utf-8").hex() == "c3a9"
assert decomposed.encode("utf-8").hex() == "65cc81"

assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
assert unicodedata.normalize("NFC", "Ａ") != "A"
assert unicodedata.normalize("NFKC", "Ａ") == "A"
assert unicodedata.normalize("NFC", " Mật khẩu ") == " Mật khẩu "

assert len("🔐".encode("utf-8")) == 4
assert len(("🔐" * 25).encode("utf-8")) == 100
~~~

This is a byte-length fixture for a specific emoji, **not** an entropy inference rule or password requirement. Byte counts of compound emojis, variation selectors, or ZWJ sequences can differ.

### Cross-Platform Integration Testing

Create a **synthetic** account on web, log in on Android/iOS, change the password via API, and reset via mobile browser. Use strings with known code points in fixtures to verify without logging passwords. Record runtime/Unicode data versions and KDF library versions when issues arise.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one glyph is always one code point | Wrong length count with combining marks/emojis | Distinguish graphemes, code points, UTF-8 bytes |
| Using JavaScript length as byte length | Incorrect for non-ASCII Unicode | UTF-8 encode before checking byte cap |
| Raw signup but NFC login | Valid accounts can get locked out | Unified profile |
| Silently trim/lowercase/casefold passwords | Alters secret beyond user intent | Keep intact outside chosen profile |
| Choosing NFKC without evaluating compatibility | Merges distinct strings | Review policy and migration |
| Trusting that the client already normalized | API/mobile may skip or differ | Backend as source of truth |
| Normalizing stored PHC strings or salts | Breaks verifier format | Process input text only before KDF |
| Changing profile for all old hashes without versioning | Old passwords fail verification | Per-record profile or recovery |
| Trying raw/NFC/NFKC until match | Expands match condition, DoS | Dispatch by trusted metadata |
| Truncating UTF-8 bytes to 72 for bcrypt | Can split mid-character and drop suffix | No silent truncation |
| Rehashing 100-byte legacy bcrypt ignoring truncation | Writes new secret with unverified suffix | Safe step-up / password reset |
| Using single-round SHA-256 because of Unicode | Cheap offline guessing | Use standard password KDF |
| Storing normalized password for debugging | Secret exposure | Store only verifier and profile |
| Turning UI locale into a new input profile | Inconsistent login | Profile independent of UI language |
| Believing normalization creates entropy | Password may still be common | Proper password policy and KDF |
| Not capping Unicode input before KDF | CPU/RAM DoS | Request cap, normalization budget, KDF quotas |

## 21. Scenario Exercise

A long-running service stores bcrypt hashes using raw UTF-8. The new version wants to migrate all accounts to Argon2id and NFC. Users frequently use Vietnamese passwords, emojis, and long passphrases.

**Question 1.** Why can directly upgrading all login paths to NFC break old bcrypt hashes?

**Hint:** Old hashes were created from raw bytes. NFC can turn decomposed representations into different bytes. You must bind a legacy profile or provide a reset path instead of blindly changing code.

**Question 2.** If the same accented letter is typed on two keyboards into canonically equivalent code point sequences, how does NFC help?

**Hint:** It brings them to the same Unicode form before UTF-8 encoding, enabling consistent verification when the profile is applied on both create and login.

**Question 3.** Why not choose NFKC just because more cases become identical?

**Hint:** NFKC also merges compatibility characters like fullwidth/ligatures; that changes the accepted password set and must undergo security/UX review.

**Question 4.** How many UTF-8 bytes does a password of 25 🔐 emojis have, and what is the risk with legacy bcrypt?

**Hint:** Each such emoji uses 4 bytes, totaling 100 bytes; legacy bcrypt may only use the first 72 bytes. Do not rehash the full long candidate when the suffix has not been verified.

**Question 5.** If a record stores Argon2id PHC `v=19`, is that enough to conclude NFC was used?

**Hint:** No. PHC records algorithm and parameters, not the Unicode input profile unless the application has separate metadata/contract.

**Question 6.** Why not try raw, NFC, NFKC, lowercase in the same request?

**Hint:** That expands the accepted secret set, performs multiple expensive KDFs, and is hard to audit. The profile must be bound to the record.

**Question 7.** Why do migration and password change need CAS?

**Hint:** An old login request must not overwrite a hash freshly reset/changed by another request.

**Question 8.** Does Unicode normalization prevent offline guessing?

**Hint:** No. The primary defense remains a password KDF with salt and work factor, hard-to-guess passwords, and DB protection. Normalization addresses input consistency.

## 22. Self-Check Questions

**1. Does a password KDF receive glyphs or bytes?**  
It receives bytes (directly or after library encoding); it does not understand character shapes.

**2. How does NFC differ from UTF-8?**  
NFC normalizes Unicode text; UTF-8 encodes text into bytes.

**3. Is NFKC always a safer choice than NFC?**  
No. Compatibility mappings can merge distinct strings and require an explicit policy.

**4. Should leading/trailing spaces in passwords be stripped automatically?**  
No. That alters secret content outside canonical normalization.

**5. What does bcrypt's 72 limit apply to?**  
It applies to **bytes**, not code points or graphemes.

**6. Why must input profiles be versioned?**  
To verify old hashes using the exact Unicode-text-to-bytes rule used at hash creation.

**7. Can an old password verifier's profile be changed without knowing the password?**  
You cannot produce an equivalent new verifier from a one-way hash alone; a verified password or reset is required.

**8. Does NFC automatically lowercase and strip Vietnamese diacritics?**  
No. Those two operations are separate transformations, not effects of NFC.

**9. Should the frontend or backend decide normalization?**  
The backend is the authoritative source; the client can assist UX but must not choose the verification profile.

**10. How does Unicode help prevent online brute force?**  
Unicode itself does not replace rate limits/MFA. It primarily needs consistent handling so the KDF verifies accurately and avoids input errors.

## Key Takeaways

**Unicode in passwords is the problem of consistently mapping text to bytes before password hashing.** Two visually identical strings can have different code points and UTF-8 bytes. NFC handles canonical equivalence; NFKC also performs compatibility mapping and cannot be swapped in arbitrarily. Define a **versioned password input profile**, apply it uniformly across signup/login/change/reset, preserve letter case and whitespace outside published transformations, and never silently truncate bytes. When migrating, verify legacy credentials under their stored profile, rehash with a fresh salt and CAS. Continue protecting password verifiers with **Argon2id/scrypt/bcrypt/PBKDF2, appropriate work factors, MFA, rate limits, and session management**, because normalization replaces none of those layers.

## References

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/) — definitions of NFC/NFD/NFKC/NFKD and canonical/compatibility equivalence.
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme clusters.
- [Python unicodedata documentation](https://docs.python.org/3/library/unicodedata.html) — normalization API.
- [Python Unicode HOWTO](https://docs.python.org/3/howto/unicode.html) — code points, encoding, and UTF-8.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, and work factors.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password policy, authentication, and anti-enumeration.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets and Unicode handling principles.
- [RFC 3629 — UTF-8](https://www.rfc-editor.org/rfc/rfc3629) — UTF-8 byte representation.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id and password KDF parameters.
