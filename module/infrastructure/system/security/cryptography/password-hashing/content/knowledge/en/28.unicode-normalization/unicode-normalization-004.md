# UTF-8 Encoding

**UTF-8 encoding** is the step that turns a Unicode character string into a **concrete byte sequence** before passing it to password hashing or a byte-based verification mechanism. In almost all password KDF APIs, what is actually processed at the cryptographic level is **bytes**, not the visual rendering of characters the user sees on screen. Two visually identical strings can produce **two different byte sequences**, leading to different password hashes and failed logins if the system lacks a consistent Unicode handling policy.

This lesson belongs to the **Unicode and Normalization** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its broader goal is storing and verifying passwords securely against **offline guessing**, distinguishing password hashing from decryptable encryption; choosing among **Argon2id, bcrypt, scrypt, and PBKDF2**, using unique salts, tuning costs, upgrading hashes, and protecting logins. The focus here is **UTF-8 along the path from text password to KDF bytes**, how it coordinates with Unicode normalization, and the consequences of changing encoding over an account's lifecycle.

> **Core principle:** define and test a consistent pipeline for **registration → login → password change → password reset → rehash**. If the policy uses Unicode normalization, perform it **before** UTF-8 encoding; then pass those exact bytes to the password KDF. Never silently `trim()`, lowercase/casefold, strip diacritics, replace unfamiliar characters with `?`, or truncate data by byte count without the user's knowledge.

## 1. Unicode Strings and Password KDF Bytes Are Two Different Layers

Users think of a password as a sequence of characters:

```text
Displayed password:  "café🔒"

App receives text:   Unicode string
       |
       v
Text policy:         whether NFC normalization is applied per published version
       |
       v
Encoding:            UTF-8
       |
       v
Byte sequence:       cryptographic input, no longer "characters"
       |
       v
Password KDF:        Argon2id / bcrypt / scrypt / PBKDF2
                     + unique salt + cost in password record
       |
       v
Encoded hash:        algorithm, version, parameters, salt, tag
```

General model for a new record:

\[
P_{\mathrm{bytes}} = \mathrm{UTF8}(\mathrm{Normalize}_{policy}(P))
\]

\[
H = \mathrm{PasswordKDF}(P_{\mathrm{bytes}},S,C)
\]

Where `P` is the password string entered by the user; `S` is a **unique random salt** from a CSPRNG; `C` holds the algorithm, version, and cost. `Normalize_policy` may be **NFC** by design decision or **no normalization** for systems that must preserve exact code points; it is **not a rule that can be changed at will**.

When verifying, the application must apply **the exact text/encoding policy corresponding to the stored record**, then let the verifier use **that record's salt and cost**. There is no step that decrypts the hash to retrieve the original password.

**Critical boundary:** UTF-8 is strictly a **character encoding**, not a security algorithm, not a salt, does not add entropy, and does not encrypt secrets. The same weak password, even when properly UTF-8 encoded, remains weak against dictionary guessing.

## 2. Unicode Code Points, Graphemes, and UTF-8 Bytes

To handle passwords properly, distinguish three concepts:

- **Code point:** a Unicode value such as `U+0041` (letter `A`), `U+00E9` (letter `é`), or `U+1F512` (lock symbol). A code point is typically written as `U+XXXX`.
- **Grapheme cluster:** a unit of text perceived by the user as one character; it may comprise **multiple code points** (for instance, `e` plus a combining acute accent, or a multi-component emoji).
- **Byte:** the unit processed by hashing libraries and many APIs. UTF-8 encodes one Unicode scalar value into **1–4 bytes**; multiple code points and multiple bytes can belong to the same grapheme.

| Illustrative String | Code Point | UTF-8 Bytes (hex) | Byte Count |
| --- | --- | --- | ---: |
| `A` | `U+0041` | `41` | 1 |
| `é` (precomposed) | `U+00E9` | `C3 A9` | 2 |
| `e◌́` (e + combining acute) | `U+0065 U+0301` | `65 CC 81` | 3 |
| `đ` | `U+0111` | `C4 91` | 2 |
| `ắ` | `U+1EAF` | `E1 BA AF` | 3 |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 |

The line `e◌́` visually displays the two components; in code, the string is `"e\u0301"`. In some fonts, `é` and `e + ◌́` look virtually identical even though their code point and byte counts differ.

### Counting Length Is Not a Single Calculation

```python
composed = "\u00e9"      # é: 1 code point, 2 UTF-8 bytes
decomposed = "e\u0301"   # e + combining acute: 2 code points, 3 bytes

assert len(composed) == 1
assert len(decomposed) == 2
assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3
```

In Python, `len(str)` usually counts **code points**, not bytes or user-perceived graphemes. In JavaScript, `string.length` counts **UTF-16 code units**; emojis outside the Basic Multilingual Plane typically have length 2 code units. Hence limits like "72 characters" and "72 bytes" are **not equivalent**, and what the UI means by "characters" must also be defined clearly.

## 3. How Does UTF-8 Encode Unicode?

UTF-8 is a **variable-length** encoding: basic ASCII characters use 1 byte; other Unicode scalar values can use 2, 3, or 4 bytes. Valid UTF-8 never uses byte sequences longer than necessary to represent the same scalar value (*overlong encoding*).

| Scalar Value Range | UTF-8 Size |
| --- | --- |
| `U+0000–U+007F` | 1 byte |
| `U+0080–U+07FF` | 2 bytes |
| `U+0800–U+FFFF` (excluding surrogates) | 3 bytes |
| `U+10000–U+10FFFF` | 4 bytes |

**Surrogates `U+D800–U+DFFF` are not valid Unicode scalar values** for direct encoding in standard UTF-8. Not every "string" object in every runtime is guaranteed to be a valid sequence of scalar values: some languages can hold **unpaired surrogates**, which must be handled consistently when accepting passwords.

### UTF-8 Does Not Mean ASCII

If an app is only tested with `password123`, encoding bugs easily hide because all ASCII characters share byte codes with ASCII. When a user enters `MậtKhẩu🔒`, accidentally using Latin-1/Windows code pages or UTF-16 yields different byte sequences or conversion failures.

For password KDFs, do not rely on the **operating system's default charset**. Explicitly specify `UTF-8`, along with the normalization and error-handling policy, across all password creation and verification paths.

### UTF-8 Is an Encoding, Not Unicode Normalization

Two distinct steps:

1. **Normalization** can transform a Unicode string into another Unicode representation per defined equivalence rules.
2. **UTF-8 encoding** turns the resulting Unicode string into a byte sequence.

Swapping their order or omitting the first step will alter the hash if the system was designed around normalization.

## 4. NFC and NFD: Two Identical-Looking Strings with Different Bytes

Unicode allows the same displayed string to have **canonically equivalent** code point representations. For example:

```text
Form A:  café
         c a f U+00E9         (precomposed é)

Form B:  cafe\u0301
         c a f e U+0301       (e + combining acute)

Both forms may look identical, yet UTF-8 differs:
  A -> 63 61 66 C3 A9
  B -> 63 61 66 65 CC 81
```

If the system does not normalize, these are **two different password strings** at the byte layer. If the policy applies NFC **before encoding**, both converge to the same form and yield identical UTF-8 bytes.

```python
import unicodedata

a = "caf\u00e9"     # "café" with precomposed é
b = "cafe\u0301"    # "cafe" + combining acute

assert a != b
assert a.encode("utf-8") != b.encode("utf-8")

assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
assert unicodedata.normalize("NFC", a).encode("utf-8") == \
       unicodedata.normalize("NFC", b).encode("utf-8")
```

| Form | Meaning | Example When Applied to Passwords |
| --- | --- | --- |
| **NFC** | Canonical decomposition then recomposition when possible | Can unify precomposed `é` and `e + acute mark` |
| **NFD** | Canonical decomposition into base code point and combining marks | Can produce more combining-mark bytes |
| **No normalization** | Preserves input code points | Two canonically equivalent forms remain two distinct passwords |

**There is no absolute mandate that every legacy system must switch to NFC immediately.** Choosing and **keeping a policy stable** matters more than a quick code fix "for consistency" that locks out existing users. If a new system chooses NFC, it must apply the exact same process across registration, verification, reset, and rehash.

## 5. NFKC and NFKD: Compatibility Equivalence Differs from Canonical Equivalence

NFKC/NFKD also apply **compatibility normalization**, which can merge characters **defined by Unicode as compatibility-equivalent** despite having different visual styles or usage. Example:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "\u2460") == "1"  # ① -> 1
assert unicodedata.normalize("NFKC", "\uff21") == "A"  # Ａ -> A
assert unicodedata.normalize("NFC", "\u2460") == "\u2460"
assert unicodedata.normalize("NFC", "\uff21") == "\uff21"
```

With passwords, this can turn **strings the user considers distinct into the same KDF input**. An NFKC policy may be reasonable for a product after UX/compatibility evaluation, yet **should not be adopted merely because "Unicode needs as much normalization as possible."**

**Do not use NFC/NFKC as a defense against all spoofed characters:** lookalike characters across scripts (*confusables/homoglyphs*) do not necessarily share representations after normalization. Anti-spoofing for **identifiers** like usernames/domains has a different threat model from **passwords**, where arbitrarily mutating the secret string can shrink the space of distinguishable strings.

### Do Not Conflate Normalization with Casefold

```text
NFC("Password")   -> "Password"
lower("Password") -> "password"

Two operations with different purposes.
```

**Do not automatically lowercase or casefold passwords**, strip Vietnamese diacritics, or convert all wide letters to ASCII unless it is an intentional policy, documented and implemented consistently from the beginning. For normal passwords, case sensitivity is part of the user's chosen secret.

## 6. Defining a Consistent Encoding Pipeline for the Entire Lifecycle

One design pattern is setting an explicit policy per password record:

```text
Password input (Unicode string)
    |
    +--> validate form/safety limits (no silent alteration)
    |
    +--> normalization per policy, e.g., NFC (if selected)
    |
    +--> strict UTF-8 encode
    |
    +--> validate byte length / chosen KDF type
    |
    +--> Password KDF with salt and cost
    |
    +--> record stores scheme + params + salt + hash + encoding profile
```

Example internal profile names could be `unicode-nfc-utf8-v1` or `unicode-raw-utf8-v1`. This name is **non-secret metadata** in the password/credential record; it tells the verifier **how to process a candidate password** to reproduce the historical hash's exact byte input.

| Stage | Where Must Consistency Hold? | Typical Mistake |
| --- | --- | --- |
| **Registration** | Pick text policy, UTF-8 encode, then hash | Browser and backend behave differently without checks |
| **Login** | Use the **stored record's profile** | Immediately applying new policy to old hashes |
| **Password change** | For new password, use current profile and fresh salt | Comparing password bytes against old hash or reusing old salt |
| **Password reset** | Separate reset token; new password normalized/encoded under new policy | Using reset token as salt/password or storing plaintext |
| **Rehash after verify** | Verify with **old** profile, then create hash with **new** profile from verified candidate | Re-hashing the old hash string to "upgrade" |
| **Mobile/Web/CLI/API** | All follow the server's chosen profile | Relying on platform default charsets |

**Never edit passwords on the frontend and hope the backend always matches.** Enforce/finalize policy at the **trusted server-side verification boundary**; the frontend can support UX, not serve as the authority for cryptographic data.

## 7. Transformations That Should Not Happen Silently to Passwords

A few lines of "friendly" code actually alter the user's secret:

```python
# ANTI-PATTERN without a transparent, compatible policy.
candidate = candidate.strip()                # Removes leading/trailing spaces
candidate = candidate.lower()                # Loses case sensitivity
candidate = candidate.replace("đ", "d")       # Strips diacritics/distinct letters
candidate = candidate.encode("ascii", "ignore")  # Drops all non-ASCII characters
```

These transformations can cause:

- A password with **leading/trailing spaces** to be treated as equal to one without spaces.
- Two strings differing in case or Vietnamese tone marks to be **collapsed into one**.
- A user typing the exact string they saved yet the server **no longer producing the same bytes** to verify.
- The app unintentionally **shrinking the set of distinguishable secret strings**, even if not always quantifiable as a specific entropy drop.

**Do not blanket-reject all Vietnamese characters or emojis** just to match ASCII examples. Most modern password managers and systems handle Unicode/UTF-8; the real need is proper encoding, policy, and testing.

### Invisible Characters and Whitespace

Unicode includes non-breaking spaces, combining marks, formatting control marks, and zero-width characters. When users copy passwords from documents, hard-to-spot characters may ride along. The UI can provide a **show-password toggle**, caps-lock indicators, password manager support, and re-entry guidance, but should not **silently filter or rewrite** part of the string solely at login.

If policy truly **bans a character class**, enforce it at **new-password creation**, explain it clearly, and provide a path for old accounts. Character-restriction policy is not normalization; avoid gratuitous password restrictions that hurt usability and encourage reuse.

## 8. Password Limits Must Be Measured in Bytes When Crypto APIs Require It

A string can be 20 visible characters long yet take more than 20 UTF-8 bytes. For bcrypt, the traditional **72-byte input limit** is a prominent example.

| Password (example) | Code Points | UTF-8 Bytes | Significance |
| --- | ---: | ---: | --- |
| `"a" * 72` | 72 | 72 | Exactly hits 72 bytes |
| `"é" * 36` | 36 | 72 | 36 code points can fill 72 bytes |
| `"😀" * 18` | 18 | 72 | 18 emojis at 4 bytes each |
| `"😀" * 19` | 19 | 76 | Can exceed bcrypt's 72-byte limit |
| `"e\u0301" * 24` without NFC | 48 | 72 | 24 graphemes, 48 code points, 72 bytes |
| `NFC("e\u0301" * 24)` | 24 | 48 | Byte length shrinks after NFC |

**Crucial point:** different bcrypt libraries/versions may **silently ignore bytes past byte 72** on legacy data, or **raise an error** when input is too long. "72 characters" is a misinterpretation; some Unicode passwords exceed 72 **bytes** even with few visible characters.

### Measuring Length Properly

```python
import unicodedata

def encoded_length(password: str) -> int:
    normalized = unicodedata.normalize("NFC", password)
    return len(normalized.encode("utf-8", "strict"))

assert encoded_length("a" * 72) == 72
assert encoded_length("é" * 36) == 72
assert encoded_length("😀" * 18) == 72
assert encoded_length("😀" * 19) == 76
assert encoded_length("e\u0301" * 24) == 48
```

This limit is specific to bcrypt due to how many libraries process input — **not a universal Unicode limit** and not a reason to impose a 72-byte maximum on Argon2id/PBKDF2/scrypt. Still, even KDFs without a 72-byte cap need reasonable input ceilings to prevent CPU/RAM DoS and uncontrolled request sizes.

## 9. Bcrypt and Unicode: 72-Byte Truncation Is a Serious Compatibility Bug

Suppose a legacy system used bcrypt with silent truncation at 72 bytes. Two passwords sharing the **first 72 bytes** while differing afterward would be treated as equivalent by the legacy verifier. If the new system swaps libraries, starts **rejecting long passwords**, or changes normalization, users may fail to log in.

**Do not fix legacy data by truncating candidate passwords to 72 bytes system-wide.** Manual truncation can:

1. Destroy string distinguishability even under the new policy.
2. Cut in the middle of a multi-byte UTF-8 character, producing invalid UTF-8 bytes if processed further as text.
3. Alter historical verification behavior if prior preprocessing existed.
4. Hide a legacy risk that the system should address through a planned migration.

### Handling Legacy Bcrypt Migration

- **Determine historical behavior** of the library and the order of normalization/encoding/byte-truncation steps.
- Verify old records with the **exact compatible verifier** of the old profile within a controlled boundary. Never write plaintext passwords to logs.
- If a long legacy password was **accepted based solely on the first 72 bytes**, it is not established that trailing bytes were ever verified. Do not silently take the entire long candidate as a new Argon2id password while assuming the full secret was verified.
- For long inputs where legacy truncated silently, consider a **step to set a new password via a secure flow** to establish a complete secret rather than creating false assurance.
- For legacy records without ambiguous truncation/limits, **rehash after successful verification** to Argon2id or an appropriate policy, generating a fresh salt and updating conditionally to avoid overwriting concurrent resets.

Some designs use preprocessing like HMAC/hashing before bcrypt to avoid the byte cap, but this requires a scheme carefully evaluated for domain separation, salts/secrets, and compatibility. **Never tack on `SHA256(password)` or `SHA256(UTF8(password))` before bcrypt** as a quick fix: it creates a new verification scheme, introduces identification/encoding risks, and breaks old data compatibility.

## 10. Python Practice: Observing UTF-8 Accurately

Example using the Python standard library to **inspect input bytes** without logging real passwords:

```python
import unicodedata

examples = {
    "ascii": "A",
    "precomposed": "\u00e9",
    "decomposed": "e\u0301",
    "vietnamese": "đ",
    "emoji": "\U0001f600",
}

for label, value in examples.items():
    raw_bytes = value.encode("utf-8", "strict")
    nfc_bytes = unicodedata.normalize("NFC", value).encode("utf-8")
    # Run ONLY on public example strings; NEVER print real password bytes.
    print(label, raw_bytes.hex(), nfc_bytes.hex())

assert examples["ascii"].encode("utf-8").hex() == "41"
assert examples["precomposed"].encode("utf-8").hex() == "c3a9"
assert examples["decomposed"].encode("utf-8").hex() == "65cc81"
assert examples["vietnamese"].encode("utf-8").hex() == "c491"
assert examples["emoji"].encode("utf-8").hex() == "f09f9880"
```

### Why Does the Example Print Hex?

Hex shows exact **byte values**; UTF-8 itself is not an "accented form" of a password. Comparing byte sequences helps test an encoding bug. In production debugging, however, **never print bytes, hex, base64, or fast digests of real passwords**. Even "debug-only" output can persist in centralized logs for months.

### Notes on `str.encode`

`encode("utf-8", "strict")` converts from Python `str` to `bytes` and raises an error upon encountering invalid Unicode state for standard UTF-8, such as a lone surrogate. Never use `errors="ignore"` or `errors="replace"` for passwords: they can **delete or substitute** user data unnoticed.

## 11. Complete Example with Argon2id: Normalize Then UTF-8 Encode

The `argon2-cffi` library exposes a low-level API accepting **bytes**, making the encoding boundary clear. The example below uses the library-generated encoded hash format, carrying salt/cost:

```python
import secrets
import unicodedata

from argon2.low_level import Type, hash_secret, verify_secret
from argon2.exceptions import InvalidHashError, VerificationError

ENCODING_PROFILE = "unicode-nfc-utf8-v1"
MAX_PASSWORD_BYTES = 1024  # Illustrative limit, select per product.


def password_to_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Expected a Unicode string")

    canonical = unicodedata.normalize("NFC", password)
    secret = canonical.encode("utf-8", "strict")
    if not (1 <= len(secret) <= MAX_PASSWORD_BYTES):
        raise ValueError("Password input size is invalid")
    return secret


def make_argon2id_record(password: str) -> dict:
    secret = password_to_bytes(password)
    encoded_hash = hash_secret(
        secret=secret,
        salt=secrets.token_bytes(16),  # Unique CSPRNG salt.
        time_cost=3,
        memory_cost=65536,           # KiB = 64 MiB.
        parallelism=1,
        hash_len=32,
        type=Type.ID,
    )
    return {
        "encoding_profile": ENCODING_PROFILE,
        "encoded_hash": encoded_hash,  # PHC bytes; DB may store as text.
    }


def verify_argon2id_record(candidate: str, record: dict) -> bool:
    if record.get("encoding_profile") != ENCODING_PROFILE:
        # Other profiles require the corresponding verifier/migration flow.
        return False
    try:
        secret = password_to_bytes(candidate)
        return verify_secret(record["encoded_hash"], secret, Type.ID)
    except (ValueError, UnicodeError, InvalidHashError, VerificationError):
        return False


record = make_argon2id_record("caf\u00e9")
assert verify_argon2id_record("cafe\u0301", record)
assert not verify_argon2id_record("cafe", record)
```

**Analysis:**

1. `password_to_bytes()` is a **single shared entry point** for both hashing and verification, with an explicit `NFC → UTF-8` policy.
2. Each record gets a fresh salt from `secrets.token_bytes(16)`. During verification, `verify_secret()` uses the **salt/cost encoded inside the PHC record**; never call a hash function with a new salt to compare strings.
3. `"caf\u00e9"` and `"cafe\u0301"` match solely because **the NFC policy was intentionally chosen**. If an old record did not use NFC, the same behavior cannot be assumed by default.
4. `memory_cost=65536`, `time_cost=3`, and `parallelism=1` are **illustrative** values, not universal production settings. Benchmark latency, RAM, concurrent verifications, and DoS exposure.
5. Real implementations must validate **type/length/algorithm/version/cost** of the record, cap concurrency, handle infrastructure errors, and perform safe rehash updates. Never trust a client-supplied `encoding_profile` to alter policy.
6. `record` in the example stores bytes of the encoded PHC; depending on the DB/framework, store and read ASCII strings **consistently** without mutating record content.

**Being able to verify a password correctly does not replace MFA, brute-force defenses, session controls, or account recovery.** A password KDF is just one part of the authentication flow.

## 12. PBKDF2 Practice: UTF-8 Bytes, Salt, and Safe Comparison

When using a low-level API like `hashlib.pbkdf2_hmac()`, the application must manage **profile, salt, PRF, iterations, length**, and compare output with an appropriate primitive:

```python
import base64
import binascii
import hashlib
import hmac
import secrets
import unicodedata

SCHEME = "pbkdf2-hmac-sha256"
PROFILE = "unicode-nfc-utf8-v1"
ITERATIONS = 600_000          # Illustrative, benchmark/check against policy.
SALT_LEN = 16
DK_LEN = 32


def pbkdf2_password_bytes(password: str) -> bytes:
    return unicodedata.normalize("NFC", password).encode("utf-8", "strict")


def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pbkdf2_password_bytes(password),
        salt, ITERATIONS, dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "profile": PROFILE,
        "iterations": ITERATIONS,
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(digest).decode("ascii"),
    }


def verify_record(candidate: str, record: dict) -> bool:
    if record.get("scheme") != SCHEME or record.get("profile") != PROFILE:
        return False
    try:
        rounds = record["iterations"]
        if type(rounds) is not int or not (100_000 <= rounds <= 2_000_000):
            return False
        salt_text = record["salt"]
        digest_text = record["digest"]
        if not isinstance(salt_text, str) or not isinstance(digest_text, str):
            return False
        if len(salt_text) > 64 or len(digest_text) > 128:
            return False

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256", pbkdf2_password_bytes(candidate),
            salt, rounds, dklen=DK_LEN
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError, binascii.Error):
        return False


record = create_record("cafe\u0301")
assert verify_record("caf\u00e9", record)
assert not verify_record("café!", record)
```

**Key points:** PBKDF2 is a password KDF, yet **not memory-hard** like Argon2id/scrypt. Using `hmac.compare_digest()` reduces byte-comparison timing leaks; it **does not guarantee the entire HTTP login is constant-time**. Bounds like `100_000–2_000_000` rounds are record-validation examples only and **do not automatically cover every legacy record**. In production, validate library Base64 decode errors, oversized inputs, and exceptions; prefer a verifier framework if it already supports safe profiles.

## 13. Scrypt and Bcrypt: Same Byte Input, Different Limits and Parameters

UTF-8 defines the **password bytes** before the KDF, yet each algorithm has distinct characteristics.

### Scrypt

```python
import hashlib
import hmac
import secrets
import unicodedata

def utf8_nfc(password: str) -> bytes:
    return unicodedata.normalize("NFC", password).encode("utf-8", "strict")

salt = secrets.token_bytes(16)
encoded = hashlib.scrypt(
    utf8_nfc("đúng-mật-khẩu"), salt=salt,
    n=2**14, r=8, p=1, dklen=32
)
candidate = hashlib.scrypt(
    utf8_nfc("đúng-mật-khẩu"), salt=salt,
    n=2**14, r=8, p=1, dklen=32
)
assert hmac.compare_digest(encoded, candidate)
```

`n,r,p` and `dklen` must be stored with the salt/derived key and **reused on verification**; the example values are not production defaults. Cap resources and validate parameters before computing.

### Bcrypt

```python
import bcrypt
import unicodedata

def bcrypt_input(password: str) -> bytes:
    data = unicodedata.normalize("NFC", password).encode("utf-8")
    if len(data) > 72:
        raise ValueError("Password exceeds bcrypt 72-byte policy")
    return data

record = bcrypt.hashpw(bcrypt_input("Mật khẩu mẫu"), bcrypt.gensalt())
assert bcrypt.checkpw(bcrypt_input("Mật khẩu mẫu"), record)
```

This is an example for **new records under an explicit byte-limit policy**, not to be used to arbitrarily reject logins for legacy silently-truncating bcrypt accounts. Bcrypt's salt/cost live inside the encoded record; `checkpw()` is the proper verification API, never generating a new hash with a different salt to compare strings.

**Algorithm selection:** Argon2id is typically the right choice for new password hashing when the platform supports it and policy permits; scrypt, bcrypt, or PBKDF2 may fit compatibility/compliance needs. Never choose among them based on "whether it supports Vietnamese" — they process **bytes**, and Vietnamese handling lies in the application's Unicode/UTF-8 pipeline.

## 14. HTTP, JSON, Browser, Mobile, and Backend Boundaries

In a web app, a password traverses several layers **before reaching the KDF**:

```text
HTML password input / mobile UI
    |
    v
JavaScript / native app request
    |
    v
JSON serializer / HTTP body (typically UTF-8)
    |
    v
Gateway / framework JSON parser
    |
    v
Server Unicode string
    |
    v
Central password normalization/UTF-8 encoding policy
    |
    v
Password KDF verifier
```

### JSON Escapes Are Not Password Bytes

A JSON request can write the character `é` directly or escaped:

```json
{"password": "caf\u00e9"}
```

Once JSON is properly parsed, the Unicode string can be `café`. **Never hash the raw JSON text**, because whether JSON uses literal characters or `\u...` is a **serialization detail**, not the password. Nor should you slice the raw HTTP body by searching for quotation marks.

### JavaScript and UTF-16

JavaScript `String` uses **UTF-16 code units**, while UTF-8 must be explicitly produced when passing to byte APIs. In JavaScript:

```javascript
const text = "😀";
console.log(text.length);                   // 2 UTF-16 code units
console.log(new TextEncoder().encode(text).length); // 4 UTF-8 bytes

const a = "\u00e9";       // é
const b = "e\u0301";      // e + combining acute
console.log(a === b);                       // false
console.log(a.normalize("NFC") === b.normalize("NFC")); // true
```

Never use JavaScript `string.length` to enforce bcrypt's **byte** limit. And never treat client-side `text.normalize("NFC")` as proof that data arriving at the server is always normalized: clients can be bypassed; the server must **finalize and enforce policy**.

**Malformed surrogate note:** some JavaScript APIs convert unpaired surrogates into the replacement character `U+FFFD` when encoding; behavior can differ from Python's `strict` encoder. If input data is not well-formed, client and server may produce inconsistent bytes. Define an explicit policy to **reject or handle invalid Unicode strings**, rather than letting one path silently replace while another rejects.

### Java/.NET and Charsets

In Java, specify the charset explicitly, such as `StandardCharsets.UTF_8`; do not rely on the process default charset. Some encoders may **replace malformed input** depending on API and configuration. If strictness is required, use an encoder mode that explicitly reports unmappable/malformed input errors. Similarly, in .NET and other runtimes, verify whether the encode function uses **replacement fallback** or throws an exception.

For passwords, prefer testable, **lossless** pipelines; a string containing characters the runtime cannot validly represent should trigger an input-validation error, never be secretly replaced with `?`.

## 15. Common Encoding Bugs That Break Login

| Bug | Symptom | Remediation |
| --- | --- | --- |
| Registration uses UTF-8, login uses Latin-1/other locale | ASCII passwords work, Vietnamese/emojis fail | Explicitly specify UTF-8 in both flows |
| Registration NFC-normalizes, login keeps NFD | Passwords look identical yet bytes differ | Share profile and normalization |
| One platform applies NFKC, another only NFC | Only certain compatibility characters merge | Enforce central policy, no silent edits |
| JavaScript uses `string.length` to cap bcrypt | 19 emojis exceed 72 bytes without UI error | Measure **post-policy UTF-8 byte length** |
| Legacy bcrypt library upgraded | Users with long passwords stop verifying | Detect 72-byte truncation and migrate safely |
| Hashing UTF-16LE strings directly on old server | Same text produces different hash than UTF-8 | Version legacy encoding, do not assume |
| Using `errors="ignore"`/`"replace"` | Characters lost/changed, reducing distinguishability | Strict encode/decode, reject malformed input |
| Hashing raw JSON body instead of `password` value | JSON escaping/key order affects hash | Parse JSON, extract string, then normalize/encode |
| Converting UTF-8 bytes to text and re-encoding wrongly | Double encoding or mojibake | Test every bytes ↔ text boundary |
| Calling `trim()` at login, not at registration | Passwords with spaces stop matching | Never arbitrarily alter secrets |
| Measuring length before normalization then encoding | Unexpectedly exceeds/passes byte cap | Define policy and check final bytes |
| Taking encoding metadata from untrusted request | Client can pick unexpected verifier variant | Read profile from server password record |

### Do Not Auto-Prepend a BOM (Byte Order Mark) to Passwords

UTF-8 **does not need a BOM** to determine byte order. Some file/charset APIs insert or strip a BOM when reading text. Passwords from forms must not pass through file handlers that prepend `EF BB BF`; if a user genuinely types code point `U+FEFF` inside a password, that is **input data** per the published policy. Distinguish a **file-format BOM** from a **character inside a password string**, and do not strip inconsistently.

### Decode Errors and Replacement Characters

Upon receiving invalid UTF-8 bytes, a strict decoder raises an error. A decoder configured with `replace` substitutes `U+FFFD` for bad sequences, creating **a different password** the user never intentionally chose. If client and server handle this differently, identical requests over two API paths can yield different verification results. Validate inputs per HTTP/JSON rules and **reject invalid encodings**, never silently altering data lossily.

## 16. Migrating When a System Changes Encoding or Normalization

Changing the Unicode pipeline in a system with existing password hashes **is not just a refactor**: old hashes store results from **historical input bytes**, and the server does not know plaintext passwords for bulk rehashing. Switching from "raw UTF-8" to "NFC + UTF-8" immediately at login can break passwords with differently represented canonically equivalent sequences.

### Classifying Legacy Systems

| Historical Policy | Upgrade Risk | Required Action |
| --- | --- | --- |
| `raw-utf8` | Same appearance can have multiple byte sequences | Verify legacy records with raw UTF-8; migrate after verification |
| `nfc-utf8` | Must preserve matching normalization and Unicode data version | Test compatibility vectors before changing runtime |
| `nfkc-utf8` | Some visually distinct strings were already merged | Do not narrow back to NFC and break logins |
| `latin1` or host-dependent code page | Cannot represent some characters or differs across hosts | Keep controlled legacy verifier or reset |
| `utf16le` | Bytes completely differ from UTF-8 | Do not apply new encoder to old hashes |
| bcrypt truncating 72 bytes post-encoding | Trailing bytes were never verified | Evaluate migration/new-password step; do not auto-trust full secret |

**Do not infer old policy from the name of a new library.** Identify the pipeline **that actually ran when records were created**, including frontend steps, server frameworks, and pre-hashing. When metadata was omitted, a migration must classify accounts, test against synthetic data, or guide users through resets when safe reconstruction is impossible.

### Controlled Profile Transition Flow

```mermaid
flowchart TD
    A["User enters password"] --> B["Read password record"]
    B --> C["Select historical verifier and encoding profile"]
    C --> D["String → normalize/encode per old profile"]
    D --> E{"Verify with old KDF, salt/cost?"}
    E -->|Mismatch| F["Generic login error; rate limit"]
    E -->|Match| G{"Sufficient basis to upgrade profile?"}
    G -->|No| H["Require new password via secure flow"]
    G -->|Yes| I["Encode candidate per new profile"]
    I --> J["Rehash with new KDF/cost and fresh salt"]
    J --> K["Conditional atomic record update"]
    K --> L["Proceed to MFA/session per policy"]
```

**You cannot migrate old password hashes to a new profile simply by re-encoding/re-hashing the stored hash string.** That creates a different secret: the new input is the old hash, not the password the user knows.

### Avoid Uncontrolled "Try Everything" Fallbacks

A hasty patch tries `raw-utf8`, `nfc-utf8`, `nfkc-utf8`, Latin-1, etc. sequentially on every login for **all accounts**, accepting whichever matches. This:

- Can **expand the accepted password set** beyond the policy the user registered under.
- Can leak an account's profile via response timing and significantly increase KDF work.
- Invites DoS if multiple Argon2id/scrypt runs execute per request.
- Makes data upgrades and verifier management hard to track.

Use a **record-bound profile** or a bounded, auditable migration flow rather than trying arbitrary unknown algorithms/encodings. When historical verification cannot be relied upon, use a **secure password reset** over a verified channel.

## 17. Unicode Version Drift and Cross-Platform Stability

Unicode rule tables and data evolve across versions. For already-assigned characters, normalization is designed with **stability guarantees** in many cases; nevertheless, systems must still evaluate runtime/library upgrades, new character handling, malformed inputs, and API differences.

### What to Document in the Deployment Profile

- Explicit **encoding profile**: e.g., `nfc-utf8-v1`, rather than a mere boolean flag `normalized=true`.
- **Unicode normalization form** and, if necessary, the Unicode data/runtime version used when the policy was published.
- **Password KDF library**, record format, PRF/params/cost, and byte handling.
- **Compatibility across web, mobile, API, and legacy apps** against a Unicode test vector suite.
- **Rehash/reset procedure** when upgrading runtimes and observing real mismatches.

A production release might change the normalization library, JSON decoding layer, or bcrypt API without touching the verification line. Therefore, **byte-level regression tests** are needed, not just verifying that the UI displays "café" nicely.

### "Stable Bytes" Does Not Mean Skipping Normalization

Preserving raw UTF-8 of input code points is a precisely definable policy, yet users may produce the same grapheme via multiple input methods/keyboards. An NFC policy can reduce this issue for canonically equivalent cases. Both approaches demand **consistency and compatibility**; never judge by intuition that normalization is always better or that passwords must never be normalized.

## 18. Protecting the Authentication Flow with Unicode and Resource-Heavy KDFs

Encoding directly affects **byte length**, input data, and processing time. A password verification endpoint needs:

1. **HTTP body size cap** and JSON/UTF-8 parsing with clear error handling; never accept giant payloads just to feed a normalizer.
2. **Post-normalization password byte cap** under an appropriate policy, roomy enough for valid passphrases yet bounded against abuse.
3. **Distributed rate limiting** per source/identifier signals and a **KDF concurrency guard**, because each Argon2id/scrypt verification can consume substantial RAM.
4. **Error responses avoiding account enumeration**: nonexistent username, wrong password, and malformed profile must return appropriate public responses without leaking an account's hash/encoding via body, status, or timing.
5. **Constant-time comparison** for derived keys when using low-level PBKDF2/scrypt directly; prefer library verifiers for Argon2id/bcrypt.
6. **MFA/passkeys and session policies** after password match; password verification alone is insufficient for a full session.
7. **Never log secret text/byte data** on encoding mismatch; record only event codes and correlation IDs for investigation.

### Hash Cost Does Not Scale Directly with UTF-8 Byte Count of a Strong Password

Some KDFs have input-processing overhead, yet the primary protection comes from algorithm cost parameters and password entropy, **not "more Unicode bytes equals more security."** A popular emoji does not magically make a password hard to guess. Password managers can generate sufficiently long random strings; Unicode and UTF-8 are requirements for **faithful representation**, not an entropy booster.

### Never Treat Normalization as Anti-Phishing

Normalization resolves equivalent representations per policy; it **does not prevent** attackers from obtaining passwords via phishing or reuse. Phishing-resistant MFA such as WebAuthn/passkeys, session management, account recovery controls, and rate limiting address those threats.

## 19. Practical Scenario: Vietnamese Password Works on Web, Fails on Mobile

**Hypothetical scenario:** a service has accounts with passwords containing accented letters and emojis. The new web version uses Python and `argon2-cffi`, running `unicodedata.normalize("NFC", password).encode("utf-8")` before hashing. The older mobile app created passwords from unnormalized Unicode strings and encoded UTF-8. During a backend upgrade, the team immediately applied NFC to all users, including old records.

Some users can still log in (especially ASCII passwords); others using Vietnamese keyboards get "wrong password" despite typing the exact string they remember. The team considers fixing it by lowercasing passwords and trying both NFC/NFD when verification fails.

### Layered Diagnosis

| Observation | Possible Explanation | What to Check |
| --- | --- | --- |
| ASCII still works normally | NFC does not alter basic ASCII strings | Test real Unicode instead of happy paths only |
| Visually identical string produces different hash | Composed/decomposed yielded different bytes | Compare **synthetic** vectors; never log user passwords |
| Mobile differed from web on historical records | Different normalization/encoding pipelines | Assign profile by storage source/version if determinable |
| Legacy bcrypt fails only on long passwords | Byte length and 72-byte truncation | Inspect legacy rules; do not truncate arbitrarily |
| Login latency spikes when trying multiple profiles | One request runs multiple KDFs | Avoid trying all fallbacks; enforce resource bounds |

### Remediation Steps

**Step 1 — Identify records:** classify accounts by how password hashes were historically created, stored source/version, and whether historical encoding policy is determinable. Never collect real passwords into logs.

**Step 2 — Write test vectors:** use `caf\u00e9`/`cafe\u0301`, Vietnamese characters, emojis, whitespace, and byte boundaries. Check **post-normalization bytes**, not just UI screenshots.

**Step 3 — Verify under old profile:** where sufficient evidence exists, run the exact old pipeline for old records; do not flip behavior globally in a single deploy.

**Step 4 — After successful verification:** you may rehash the verified candidate under the current profile with a **fresh salt, new cost**, and conditional write. If an old profile truncated input or stripped characters such that the full candidate password cannot be trusted, require **setting a new password** via a secure recovery flow.

**Step 5 — Authentication controls:** maintain rate limiting, MFA/passkeys, generic error messages, secret-free audit events; monitor login failure/recovery spikes after rollout, especially on mobile.

### Why Not Just Lowercase?

Lowercasing alters strings that users treat as distinct; it does not fix composed/decomposed differences. Trying every encoding/normalization variant can also expand the accepted password set and add KDF cost. The right fix is **explicit profiles, controlled migration, and byte-level tests**.

## 20. Common Misconceptions

**"UTF-8 is a password encryption algorithm."** No. UTF-8 encodes text into bytes; secrets must be protected with a one-way password KDF with proper salt/cost, not just encoding.

**"If the user sees the same characters, the bytes must be identical."** No. Precomposed `é` and `e + U+0301` can render identically yet differ in bytes without normalization.

**"Calling `normalize("NFKC")` is always safest."** No. NFKC also performs compatibility folding, which can make distinct input strings equivalent. Policies must be chosen intentionally.

**"NFC turns passwords into lowercase."** No. NFC is canonical normalization, not casefold or lowercase.

**"Bcrypt's 72 characters means 72 emojis."** False. The historical limit is **72 bytes**, and an emoji like `😀` takes 4 UTF-8 bytes.

**"A legacy bcrypt account succeeding with a long password means all bytes were checked."** Not necessarily. Under silent 72-byte truncation, trailing bytes may never have been verified.

**"You can fix Unicode errors using `encode(errors="ignore")`."** No. It can drop data and make distinct strings match unexpectedly.

**"Hashing the whole JSON body is right because JSON is already UTF-8."** No. JSON is a transport format with escapes, field ordering, and whitespace that are not the password; parse first and process the **password value**.

**"Normalizing on the frontend is enough."** No. Clients can be bypassed, and platforms behave differently. The server must own the canonical pipeline.

**"Switching all old hashes to NFC fixes login automatically."** No. Hashes derived from old bytes cannot transform on their own; verify under the old profile or reset.

**"Unicode uses more bytes, so Unicode passwords are always stronger than ASCII."** No. Guessability depends on entropy and password selection, not merely byte length of the representation.

**"Adding MFA makes encoding bugs unimportant."** No. Users still must pass the password factor; encoding bugs can lock out legitimate users and drive recovery abuse.

## 21. Implementation Checklist and Self-Check Questions

### Password UTF-8 Encoding Checklist

- [ ] Is an explicit **encoding profile** defined for new passwords (e.g., NFC → UTF-8), or is a no-normalization policy explicitly documented?
- [ ] Do registration, login, password change, reset, and rehash use **the exact profile corresponding to the record**, without silent changes?
- [ ] Are **code points, grapheme clusters, UTF-16 code units, and UTF-8 bytes** distinguished when setting limits and displaying length?
- [ ] Are Unicode passwords explicitly encoded as UTF-8, **without relying on locale/default charset**?
- [ ] Are invalid Unicode cases handled explicitly, without using `ignore`/`replace` that loses secret data?
- [ ] Are passwords never automatically `trim`med, `lower`ed, `casefold`ed, stripped of Vietnamese diacritics, or stripped of invisible characters?
- [ ] Have NFC/NFD/NFKC/NFKD, compatibility folding, and the security/UX impact of each option been evaluated?
- [ ] Is bcrypt checked for the **72-byte post-encoding limit**, with separate compatibility handling for legacy accounts?
- [ ] Does the password record store the necessary algorithm, version, salt, cost, and encoding profile; are fresh salts generated by a **CSPRNG**?
- [ ] Does the verifier use the **stored salt/cost**, rather than generating a new hash with a random salt and comparing strings?
- [ ] Is there a test vector suite covering ASCII, Vietnamese diacritics, composed/decomposed, combining marks, emojis, whitespace, and byte boundaries?
- [ ] Do web/mobile/API clients follow the same server policy, never hashing raw JSON text or platform-specific UTF-16LE?
- [ ] Does migration from legacy encoding/normalization avoid trying arbitrary fallbacks and avoid re-hashing old hashes as plaintext?
- [ ] Are input caps, rate limiting, KDF concurrency limits, generic error messages, MFA/passkeys, and secret-free auditing in place?
- [ ] Has compatibility been tested when upgrading runtimes, frameworks, Unicode libraries, bcrypt, or KDFs?

### Self-Check Questions

1. What role does UTF-8 play when storing password hashes? Does it increase entropy or replace a KDF?
2. How do precomposed `é` and `e\u0301` differ in code points and bytes before NFC? What about after NFC?
3. Are a grapheme, a code point, a UTF-16 code unit, and a byte the same unit?
4. Why must bcrypt's 72-**byte** limit be checked after normalizing/encoding, rather than relying on UI character count?
5. How many UTF-8 bytes is `😀`? How can 19 of these emojis exceed bcrypt's threshold?
6. What effect does NFKC have on `①` and `Ａ`? Why shouldn't it be applied blindly to passwords?
7. Why can `lower()`, `strip()`, or `errors="ignore"` alter the meaning of a password?
8. With PBKDF2 handling bytes manually, what metadata must the application store and which byte-comparison function should it use?
9. When migrating from legacy raw UTF-8 to NFC+UTF-8, can you immediately change verification for all old hashes?
10. If legacy bcrypt truncated a long password at 72 bytes, can you confidently rehash the entire long candidate to Argon2id as a verified secret?
11. Why must hex dumps of real passwords never be written to logs when debugging encoding issues?
12. If the frontend normalizes to NFC while the backend skips checks, which clients or requests can create mismatches?
13. What is the difference between Unicode normalization and using a unique salt from a CSPRNG?
14. When login fails due to an old profile, how must the system handle messaging/rate limits/MFA to avoid enumerating accounts or causing DoS?

**Remember:** **UTF-8 determines the exact bytes fed into the password KDF**; Unicode normalization (if any) is a **separate step that must be designed consistently**. Never silently mutate passwords, never count code points as bytes, never ignore bcrypt's 72-byte limit, and never apply a new policy to legacy hashes without a migration plan. Store password hashes using **Argon2id/scrypt/bcrypt/PBKDF2 with unique salts and appropriate costs**, then protect login with rate limiting, MFA/passkeys, safe error messages, and controlled recovery workflows.
