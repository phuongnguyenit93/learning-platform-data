# Special Character Testing: Unicode and Normalization in Passwords

## 1. Why Must Passwords with Special Characters Be Tested Separately?

A user sets the password `Cà-phê 🔒 2026!` and registers successfully on their phone. The next day, they log in on a computer, see an identical-looking string, yet the app reports an incorrect password. The issue may not be the Argon2id algorithm: the application may have **altered Unicode representations, stripped whitespace, encoded differently, or enforced byte limits** between two processing paths.

A subtler example is the letter `é`:

```text
Form 1: U+00E9               LATIN SMALL LETTER E WITH ACUTE
Form 2: U+0065 U+0301        LATIN SMALL LETTER E + COMBINING ACUTE

Rendering is usually nearly identical.
UTF-8 and code point counts DIFFER when unnormalized.
```

Password hashing functions take **byte sequences** (or take strings and convert them to bytes internally). If two paths produce different bytes, `verify()` can fail even though the user believes they typed the exact right password.

The lesson **"Special Character Testing"** belongs to the **Unicode and Normalization** chapter, **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's goal is storing and verifying passwords resiliently against offline guessing, distinguishing password hashing from encryption, using Argon2id/bcrypt/scrypt/PBKDF2, salts and work factors, hash upgrades, and securing the login flow.

After this lesson, you can:

1. Distinguish **UTF-8 bytes, code points, UTF-16 code units, and grapheme clusters**.
2. Design tests for **Vietnamese diacritics, combining characters, emojis, spaces, invisible characters, punctuation, NUL, control characters**, and special API inputs.
3. Understand the effects and trade-offs of **NFC/NFD/NFKC/NFKD**, without arbitrarily `trim()`ming, `lower()`ing, or `casefold()`ing passwords.
4. Keep input transformation rules **consistent across registration, login, change/reset, and rehash**, including for legacy accounts.
5. Use password hashing APIs correctly, especially regarding **bcrypt's 72-byte limit in many implementations**, while avoiding serialization, database, logging, and timing pitfalls.

**Critical rule:** never "sanitize" passwords by stripping unfamiliar characters arbitrarily. **Explicitly specify encoding/normalization**, enforce policy at creation, preserve the secret per the exact rule at verification, and never alter passwords silently.

## 2. Unicode Has Multiple Ways to Measure Length

A string a user perceives as "one character" can consist of multiple code points and multiple UTF-8 bytes.

| Displayed String | Representation | Python Code Points | UTF-8 Bytes | Typical Grapheme Clusters |
| --- | --- | ---: | ---: | ---: |
| `A` | U+0041 | 1 | 1 | 1 |
| `é` | U+00E9 | 1 | 2 | 1 |
| `é` | U+0065 U+0301 | 2 | 3 | 1 |
| `ắ` | U+1EAF | 1 | 3 | 1 |
| `ắ` | U+0061 U+0306 U+0301 | 3 | 5 | 1 |
| `🔒` | U+1F512 | 1 | 4 | 1 |
| `👩‍💻` | U+1F469 U+200D U+1F4BB | 3 | 11 | 1 |

The grapheme cluster counts here follow common Unicode segmentation; some display environments or Unicode versions may differ. **Code point** is the Unicode character unit, not the "visible character"; **grapheme cluster** aligns closely with what users perceive as one character; **UTF-8 bytes** are what cryptographic primitives typically receive.

In Python:

```python
decomposed = "e\u0301"
composed = "\u00e9"

assert decomposed != composed
assert len(decomposed) == 2
assert len(composed) == 1
assert len(decomposed.encode("utf-8")) == 3
assert len(composed.encode("utf-8")) == 2

emoji = "🔒"
assert len(emoji) == 1               # Python: code points
assert len(emoji.encode("utf-8")) == 4
```

In browser JavaScript, `"🔒".length` is typically **2 UTF-16 code units**, not 1 code point or 4 bytes. Thus using `password.length` on the frontend as the sole security check can diverge from the backend. If the UI displays a "character" count, specify the metric clearly; the backend may still need **byte caps** to control resources.

### Length Is Not Entropy

A password containing many emojis **is not automatically hard to guess** if it follows a common pattern, such as repeating the same symbol. Passwords should be sufficiently long, absent from blocklists, and unpredictable; a Unicode character counter is merely part of input validation, not a reliable entropy meter for human-chosen passwords.

## 3. Common Unicode Normalization Forms

Unicode defines character normalization forms:

| Form | Meaning | Conceptual Example | Trade-Off in Passwords |
| --- | --- | --- | --- |
| **NFC** | Canonical composition: merges canonically equivalent sequences where composed forms exist | `e + ◌́` becomes `é` | Reduces input-method/diacritic representation errors; still allows some differing byte inputs to match |
| **NFD** | Canonical decomposition: splits into canonically decomposed forms | `é` becomes `e + ◌́` | Canonically equivalent to NFC yet uses more code points |
| **NFKC** | Compatibility composition: also merges compatibility-equivalent characters | Fullwidth Latin letters can become normal Latin letters | Changes many visually distinct characters; must weigh effect on password space |
| **NFKD** | Compatibility decomposition | Also splits compatibility representations | Similar to NFKC but in decomposed form |
| **Unnormalized** | Stores bytes corresponding directly to input | `é` and `e + ◌́` are two distinct inputs | Requires every client to preserve exact representation; can cause confusing errors |

**NFC and NFKC are not the same.** For certain characters, NFKC turns visually distinct strings into identical values, such as fullwidth forms and ASCII equivalents. That can help compatibility in some apps, yet also reduces distinctions users may expect. Do not silently switch to NFKC merely because it "normalizes more aggressively."

Python example:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert unicodedata.normalize("NFC", decomposed) == composed
assert unicodedata.normalize("NFD", composed) == decomposed

fullwidth = "\uff21"  # FULLWIDTH LATIN CAPITAL LETTER A
assert unicodedata.normalize("NFC", fullwidth) == fullwidth
assert unicodedata.normalize("NFKC", fullwidth) == "A"
```

### 3.1. Normalization Is Not an "Anti-Phishing" Security Feature

NFC **does not unify** all lookalike characters. For example, Latin `a` (`U+0061`) and Cyrillic `а` (`U+0430`) look nearly identical yet are two distinct code points. Do not build a custom "lookalike replacement table" to force passwords into ASCII, as that merges distinct secrets and creates unpredictable behavior.

Password normalization aims to **ensure inputs are processed consistently under an explicit policy**, not to solve every display, confusable, or phishing problem.

### 3.2. Rules Must Be Chosen Up Front and Versioned

For new systems, consider **NFC before password hashing and before every verification**, using consistent UTF-8 encoding. Where historical accounts already store raw input bytes, you cannot alter verification policy overnight without a compatibility plan.

Store an input-processing version such as `nfc_utf8_v1` or `raw_utf8_legacy` in trusted record metadata. **Hash algorithm and normalization are two separate decisions**: the `$argon2id$` prefix indicates only the KDF algorithm, not how the frontend/backend normalized the password at creation.

## 4. Transformations That Easily Corrupt Passwords

Avoid calling these functions on passwords out of name/email-handling habit:

| Operation | Example | Why Is It Dangerous When Done Silently? |
| --- | --- | --- |
| `strip()` / `trim()` | `" Mat khau "` becomes `"Mat khau"` | Leading/trailing spaces may be intentionally chosen by the user |
| `lower()` / `casefold()` | `"ABC"` becomes `"abc"` | Turns previously distinct passwords into the same secret |
| Stripping Vietnamese diacritics | `"mật khẩu"` becomes `"mat khau"` | Merges meaningfully distinct strings, reducing distinguishability |
| Replacing all whitespace with space | Tab/newline/NBSP turned into `U+0020` | Alters the secret and causes client inconsistency |
| Stripping invisible characters | `U+200B`, `U+200D`, or directional marks | Can break ZWJ emojis or user-saved inputs |
| HTML escaping | `&` becomes `&amp;` | Escaping is for HTML rendering, not pre-KDF input |
| Arbitrary URL decoding | `%20` becomes space | Easily mutates passwords across multiple decode passes |
| Slicing by bytes/code units without checking | Drops end of password | Distinct inputs can be accepted as identical |

**Account identifiers** like email can have their own normalization rules; **passwords are not identifiers**. Never apply username helpers to password fields.

If a product decides to **reject** certain control characters during **new-password creation** for compatibility/UX reasons, inform users clearly, enforce on the backend, and maintain a plan for existing passwords. **Explained rejection** differs from **silently altering input and saving it**.

## 5. Special Character Test Matrix

Testing only `Password123!` is insufficient. A test suite must include cases that shift representations, are hard to spot visually, or affect transport layers.

| Category | Illustrative Input | Expectation to Verify |
| --- | --- | --- |
| ASCII punctuation | `' " \ / : ; ? # & = + %` | Not misinterpreted as SQL/HTML/URL syntax |
| Password with internal spaces | `"goi y bao mat"` | Spaces preserved accurately, not collapsed |
| Leading/trailing spaces | `" password "` | Not auto-trimmed if accepted by policy |
| Tab | `"a\tb"` | Bytes preserved or explicitly rejected per new policy |
| Newline | `"a\nb"` | Not converted to space/stripped; avoids form/JSON errors |
| NUL `U+0000` | `"a\x00b"` | No C-string truncation; API handles consistently |
| NBSP `U+00A0` | `"a\u00a0b"` | Not equated to `U+0020` if policy uses NFC only |
| Zero-width space `U+200B` | `"a\u200bb"` | Not silently stripped; UX guidance if needed |
| Zero-width joiner `U+200D` | `"👩‍💻"` | Does not break multi-code-point emoji sequences |
| Variation selector | `"❤\ufe0f"` | Does not drop `U+FE0F`; verify rendering |
| Combining characters | `"e\u0301"` | Can match `"\u00e9"` when using NFC |
| Vietnamese stacked marks | `"a\u0306\u0301"` | Can match `"\u1eaf"` when using NFC |
| Han characters | `"密码安全"` | Multi-byte UTF-8, still verifies properly |
| Arabic/Hebrew | `"مرحباשלום"` | Logical input order not reversed by bidi |
| RTL override `U+202E` | `"ab\u202ecd"` | Do not trust display order; if blocked, block consistently |
| Latin/Cyrillic lookalikes | `"pa\u0441s"` vs `"pacs"` | Do not arbitrarily merge cross-script characters |
| Fullwidth | `"\uff21BC"` vs `"ABC"` | Distinct under NFC; can match under NFKC |
| Non-BMP emojis | `"🔒🧩"` | Test UTF-16/UTF-8 differences and keyboards |
| Multi-part ZWJ emojis | `"👩‍💻👨‍👩‍👧"` | Test segmentation and paste |
| Literal backslash-u | `"\\u00e9"` | Distinct from actual character `"\u00e9"` |
| HTML angle-bracket chars | `"<script>&'\""` | Never reflected unsafely into HTML/logs |
| Very long password | Thousands of valid UTF-8 bytes | Input/resource caps enforced before KDF |
| Malformed UTF-8 input | Bytes forming invalid UTF-8 | Rejected at parse/encoding layer, not replaced with `U+FFFD` |
| Lone surrogate in internal string | `"\ud800"` | Fails strict UTF-8 encoding; handled safely |

In the table, strings using `\u...`/`\x00` are **escape notation to describe tests**, not always literal visible characters. Use `repr()`, code point notation, or hex **inside isolated test environments**, never logging real user passwords just to diagnose issues.

### 5.1. Test **Input Pairs**, Not Only Individual Strings

At least three comparison types need tests:

1. **Canonical equivalence:** `"e\u0301"` and `"\u00e9"` must yield identical **post-NFC bytes** if policy uses NFC.
2. **True distinction:** `"a"` and `"\u0430"` (Cyrillic a) must remain distinct unless policy merges confusables.
3. **Policy-dependent distinction:** `"\uff21"` and `"A"` differ under NFC yet match under NFKC; tests must assert the exact published policy.

Never write tests based on "looks alike" without specifying the normalization form.

## 6. End-to-End Testing from UI to Backend: Which Layers Does Input Cross?

Unicode bugs can appear at any layer, even when the password hashing function itself is accurate.

```mermaid
flowchart TD
    A["Type/paste password in browser or mobile"] --> B["Form, password manager, keyboard, and Unicode"]
    B --> C["JSON/form encoding over TLS"]
    C --> D["Backend parse + strict UTF-8 + input size"]
    D --> E["Select input_policy from trusted metadata"]
    E --> F["NFC or raw per policy; consistent UTF-8 encode"]
    F --> G["Argon2id/bcrypt/scrypt/PBKDF2 with salt/cost"]
    G --> H[("Store verifier and metadata in database")]
    I["Login: enter candidate password"] --> J["Parse, select historical hash policy"]
    H --> J
    J --> K["Exact encoding/normalization then verify"]
    K --> L{"Match?"}
    L -->|No| M["Generic error + rate limit; never leak password"]
    L -->|Yes| N["MFA/session; rehash if needed per policy"]
```

### 6.1. Browser and Keyboards

- Test **direct typing, password manager paste, autofill, mobile keyboards**, and different Vietnamese IMEs.
- Ensure `input type="password"` does not auto-capitalize, autocorrect, or alter Unicode uncontrollably; UI attributes help UX yet **the backend remains policy enforcer**.
- Test submitting via Enter, Submit button, opening/closing virtual keyboards, and IME composition: never capture the string before composition finishes.
- Never add or strip whitespace when receiving form data, even when values pass through state management or validation libraries.

### 6.2. JSON and Encodings

JSON can transmit Unicode characters literally or via `\uXXXX` escapes; after proper parsing they must produce **the exact same code point string**. Yet a string containing a **literal** backslash and `u` is a different input.

```json
{"password":"caf\u00e9"}
```

and

```json
{"password":"café"}
```

after standard JSON parsing both represent `café`. Conversely, a field with literal text `caf\\u00e9` is a different secret. Avoid double-decoding or re-processing escapes on passwords after the JSON parser completes.

In URL-encoded forms, `+` may decode to a space under form-encoding rules; **never** manually concatenate query strings or send passwords in URLs. Use API clients that encode forms/JSON properly over HTTPS.

### 6.3. API, Database, and Infrastructure

- Passwords must travel over **TLS/HTTPS**; ad-hoc client-side hashing does not replace transport protection.
- Never pass passwords in command-line arguments, query strings, logs, or analytics.
- Databases should store **the library-emitted text/byte hash**, not plaintext passwords. Case-insensitive collation on an email column does not mean passwords are case-insensitive.
- When storing `input_policy`, it is controlled **server-side** metadata; never let clients supply it to find a truthy verify path.
- Invalid-input API errors must return controlled responses without leaking stack traces, passwords, or secret hex bytes.

## 7. Designing a Versioned Input Policy

A new system might choose:

```text
input_policy = nfc_utf8_v1

On REGISTRATION or PASSWORD CHANGE/RESET:
    receive Unicode string
    validate size and valid encoding
    apply NFC once on backend
    strict UTF-8 encode
    enforce new password policy
    hash with chosen KDF and fresh salt
    store hash and input_policy

On LOGIN:
    read input_policy from stored record
    transform candidate using THAT EXACT historical policy
    verify against historical hash/salt/cost
    DO NOT apply new policy before verify in a way that locks out old passwords
```

### 7.1. Why Cap Both Before and After Transformation?

A massive string can burn CPU/RAM during parsing and normalization **even before the password KDF**. Therefore:

1. Set payload size ceilings at the gateway/framework.
2. Check maximum raw code points/bytes under an explicit technical cap.
3. Encode/normalize using standard APIs, never hand-written accent tables.
4. Check output bytes; algorithms and libraries impose their own limits.

A technical byte ceiling does not mean forcing users to set passwords at least that many **minimum** bytes; never apply new-password minimum rules to reject verifying historical passwords.

### 7.2. Python Input Encoding Example

```python
import unicodedata

MAX_INPUT_CODE_POINTS = 4096   # Illustrative technical ceiling only.
MAX_INPUT_UTF8_BYTES = 4096
CURRENT_INPUT_POLICY = "nfc_utf8_v1"
LEGACY_INPUT_POLICY = "raw_utf8_v0"


def password_bytes(password: str, input_policy: str) -> bytes:
    """Process input consistently, no trim/casefold/diacritic stripping."""
    if not isinstance(password, str):
        raise ValueError("Expected Unicode password")
    if len(password) > MAX_INPUT_CODE_POINTS:
        raise ValueError("Password input exceeds technical limit")

    # Reject unencodable surrogates and huge inputs early.
    raw = password.encode("utf-8", "strict")
    if len(raw) > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Password input exceeds technical limit")

    if input_policy == CURRENT_INPUT_POLICY:
        prepared = unicodedata.normalize("NFC", password)
    elif input_policy == LEGACY_INPUT_POLICY:
        prepared = password
    else:
        raise ValueError("Unsupported password input policy")

    result = prepared.encode("utf-8", "strict")
    if len(result) > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Password input exceeds technical limit")
    return result
```

**Code limitations:** 4096 only illustrates a resource-cap policy; choose values based on UX, runtime, and real load. `password_bytes` **does not judge password strength** or authenticate users; empty input may pass through for legacy verifier metadata handling, whereas new-password creation must enforce dedicated minimum/blocklist rules.

`str.encode("utf-8", "strict")` can raise `UnicodeEncodeError` on lone surrogates; real endpoints must catch it, return a safe response, and keep password contents out of logs. Never use `errors="ignore"` or `errors="replace"` because they **silently alter the secret**.

## 8. Argon2id Practice: Consistent Hashing/Verification for Unicode

`argon2-cffi` provides an API to hash with a random salt and verify using the salt/cost stored in the hash. Applications should pass **bytes produced by a consistent policy**, never generating a fresh salt at verification.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, illustrative only; benchmark in practice.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def create_password_record(password: str) -> dict[str, str]:
    # Prior step: validate new password per policy/compromised blocklist.
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    return {
        "input_policy": CURRENT_INPUT_POLICY,
        "password_hash": hasher.hash(prepared),  # Fresh CSPRNG salt.
    }


def verify_password_record(
    stored: dict[str, str], candidate: str
) -> bool:
    try:
        # Metadata must come from controlled server database,
        # NEVER from a client-chosen parameter.
        prepared = password_bytes(candidate, stored["input_policy"])
        return hasher.verify(stored["password_hash"], prepared)
    except (KeyError, TypeError, ValueError, UnicodeError,
            InvalidHashError, VerificationError):
        return False
```

Round-trip example:

```python
password = "Đừng tự cắt dấu nhé 🔒!"
record = create_password_record(password)

assert verify_password_record(record, password)
assert not verify_password_record(record, "Đừng tự cắt dấu nhé 🔒?")

precomposed = "Cafe\u0301 an toan!"
record2 = create_password_record(precomposed)
assert verify_password_record(record2, "Caf\u00e9 an toan!")
```

This snippet illustrates **data principles**, not a complete registration/login endpoint. Production needs rate limits, KDF quotas, concurrency handling, new-password policy checks, MFA/sessions, protected logging, and library version testing.

### 8.1. Why Not Compare Two Full Hash Strings?

Argon2id generates a fresh salt on each hash; `hash(password)` call 1 and call 2 return different strings even for the same password. At login, call `verify(stored_hash, candidate)` to use **the stored hash's salt/cost**, never re-hashing with a random salt to compare strings directly.

### 8.2. A Small Note on Encoding

If a password hashing API accepts `str`, it may UTF-8 encode internally. Having the application transform input and encode once explicitly clarifies the contract. **Never UTF-8 encode twice** (e.g., taking a hex/base64 string of the password and hashing that) or change encoding between registration and login.

## 9. Special Caveat: Bcrypt Typically Limits Input to 72 Bytes

Many traditional bcrypt implementations process at most **72 input bytes**, not 72 "visible characters." Some older library versions silently truncate, whereas newer versions raise an error instead of truncating. Thus code point counts are insufficient to evaluate bcrypt inputs.

Example:

```python
emoji_password = "🔒" * 19
encoded = emoji_password.encode("utf-8")

assert len(emoji_password) == 19
assert len(encoded) == 76  # 19 × 4 bytes.
assert len(encoded) > 72
```

If a system silently truncates the tail, two distinct passwords sharing a byte prefix can be accepted interchangeably. This is especially hazardous when the UI fails to explain it; never use silent truncation as a compatibility strategy for new registrations.

### 9.1. Distinguishing New Registration and Legacy Verification

| Flow | Requirement |
| --- | --- |
| Creating **new** bcrypt hash | Check byte count **post input policy**; if over the deployed version's limit, reject explicitly or pick Argon2id rather than truncating |
| Verifying **historical** bcrypt | Know exact library version and 72-byte behavior at hash creation; avoid locking old accounts via incompatible new rules |
| Migrating bcrypt to Argon2id | Verify successfully under historical rules, then create Argon2id hash with current salt/cost; input policy switches require separate decision and tests |
| Checking Unicode | Compare code points/bytes, NUL, emojis, combining marks on both client and backend; never alter input automatically |

For new systems needing long Unicode passphrases, **Argon2id** or another suitable KDF avoids the 72-byte limit issue more cleanly. Still, Argon2id/scrypt/PBKDF2 require size ceilings to prevent DoS and keep memory/CPU bounded.

## 10. PBKDF2 and Scrypt: Bytes Must Be Consistent

When calling `hashlib.pbkdf2_hmac` or `hashlib.scrypt` directly, the application is responsible for normalizing, encoding, CSPRNG salt generation, storing metadata, and comparing verifiers appropriately.

### 10.1. Illustrative PBKDF2-HMAC-SHA256

```python
import hashlib
import hmac
import secrets

PBKDF2_ROUNDS = 600_000  # Example; evaluate against requirements and benchmark.


def make_pbkdf2_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)  # Fresh per hash.
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    verifier = hashlib.pbkdf2_hmac(
        "sha256", prepared, salt, PBKDF2_ROUNDS, dklen=32
    )
    return {
        "algorithm": "pbkdf2_hmac_sha256",
        "input_policy": CURRENT_INPUT_POLICY,
        "salt_hex": salt.hex(),
        "iterations": PBKDF2_ROUNDS,
        "digest_hex": verifier.hex(),
    }


def check_pbkdf2_record(record: dict[str, object], candidate: str) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        if not (100_000 <= iterations <= 2_000_000):
            return False
        salt = bytes.fromhex(str(record["salt_hex"]))
        expected = bytes.fromhex(str(record["digest_hex"]))
        if len(salt) != 16 or len(expected) != 32:
            return False
        prepared = password_bytes(candidate, str(record["input_policy"]))
        actual = hashlib.pbkdf2_hmac(
            "sha256", prepared, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

`hmac.compare_digest()` prevents certain timing leaks from early-exit byte comparisons, yet **does not make the whole endpoint constant-time** when missing-account lookups skip the KDF or legacy algorithms/costs differ. With Argon2id/bcrypt APIs, prefer the library's `verify()`/`checkpw()`.

### 10.2. Scrypt and Metadata

For scrypt, the principle matches PBKDF2:

```python
def scrypt_hash_for_new_password(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)
    prepared = password_bytes(password, CURRENT_INPUT_POLICY)
    n, r, p = 1 << 15, 8, 1  # Illustrative; needs benchmarking.
    output = hashlib.scrypt(
        prepared, salt=salt, n=n, r=r, p=p,
        dklen=32, maxmem=128 * 1024 * 1024,
    )
    return {
        "algorithm": "scrypt",
        "input_policy": CURRENT_INPUT_POLICY,
        "salt_hex": salt.hex(),
        "n": n, "r": r, "p": p,
        "digest_hex": output.hex(),
    }
```

On verification, reuse the exact **salt, `n/r/p`, and input policy stored in the record**; never generate a new salt. All metadata values must fall within an allowlist of permitted historical configurations to prevent parameter injection exhausting RAM.

## 11. Python Tests: Round-Trip, Canonical Equivalence, and True Distinctions

Tests should assert **relationships** across inputs (metamorphic tests), not just a few hardcoded values. The pytest snippets below use `create_password_record` and `verify_password_record` from section 8; these are **illustrative code, not executed inside this lesson**.

### 11.1. Round-Trip with Special Characters

```python
import pytest


@pytest.mark.parametrize("password", [
    "Password with spaces!",
    "  co dau cach dau cuoi  ",
    "Dấu tiếng Việt: ắ ễ ộ!",
    "emoji 🔒🧩👩‍💻",
    "quote ' \" slash / backslash \\",
    "punctuation < > & = ? + % #",
    "a\tb",
    "a\nb",
    "a\x00b",
    "a\u00a0b",      # NBSP
    "a\u200bb",      # zero-width space
    "ab\u202ecd",    # bidi override
    "\uff21BC",      # fullwidth A
    "مرحباשלום",    # mixed scripts
    "🔒" * 19,       # >72 bytes, still handled by Argon2id.
])
def test_special_character_round_trip(password):
    record = create_password_record(password)
    assert verify_password_record(record, password)
```

In a real system, **new-password policy** may disallow extremely short strings or certain control characters; split tests accordingly:

- **Codec/KDF layer tests** to confirm Unicode and binary handling.
- **Registration API tests** to confirm explicit rejection per policy.
- **Legacy login API tests** so users with valid hashes under old rules are not locked out.

Never craft tests that silently mutate inputs to "pass" policy.

### 11.2. NFC Must Preserve Canonical Equivalence

```python
@pytest.mark.parametrize("decomposed,composed", [
    ("e\u0301", "\u00e9"),
    ("a\u0306\u0301", "\u1eaf"),  # Vietnamese: ắ
])
def test_nfc_equivalent_passwords(decomposed, composed):
    prefix = "prefix-keo-dai-"
    first = prefix + decomposed
    second = prefix + composed

    assert first != second
    assert password_bytes(first, CURRENT_INPUT_POLICY) == \
           password_bytes(second, CURRENT_INPUT_POLICY)

    stored = create_password_record(first)
    assert verify_password_record(stored, second)
```

### 11.3. Must Not Merge Distinct Strings Under NFC Policy

```python
@pytest.mark.parametrize("left,right", [
    ("Aa-12345", "aa-12345"),      # Case difference.
    ("a-123456", "\u0430-123456"),  # Latin a vs Cyrillic a.
    ("A-123456", "\uff21-123456"),  # Normal A vs fullwidth A.
    ("a b-1234", "ab-1234"),       # Space is part of secret.
    ("a b-1234", "a\u00a0b-1234"), # Space vs NBSP under NFC.
    ("abc-1234", "abc-1234 "),     # Trailing space.
    ("ab-12345", "a\u200bb-12345"),# Zero-width space.
])
def test_nfc_does_not_fold_unrelated_inputs(left, right):
    assert password_bytes(left, CURRENT_INPUT_POLICY) != \
           password_bytes(right, CURRENT_INPUT_POLICY)
    stored = create_password_record(left)
    assert not verify_password_record(stored, right)
```

### 11.4. Legacy Raw-UTF8 Must Behave Differently

```python
def test_legacy_raw_utf8_keeps_canonical_forms_distinct():
    raw = "e\u0301-passphrase"
    composed = "\u00e9-passphrase"
    assert password_bytes(raw, LEGACY_INPUT_POLICY) != \
           password_bytes(composed, LEGACY_INPUT_POLICY)

    legacy_hash = hasher.hash(password_bytes(raw, LEGACY_INPUT_POLICY))
    stored = {
        "input_policy": LEGACY_INPUT_POLICY,
        "password_hash": legacy_hash,
    }
    assert verify_password_record(stored, raw)
    assert not verify_password_record(stored, composed)
```

This shows why **you must not apply a new input policy to all historical hashes**. Two NFC-equivalent representations may **not** be equivalent for accounts stored under a raw policy.

## 12. Testing Byte Caps, Invalid Unicode, and Rejection Behavior

A system must avoid turning valid input into a different secret while still **bounding load and rejecting invalid data** consistently.

```python
def test_utf8_byte_length_not_visual_length():
    password = "🔒" * 19
    assert len(password) == 19
    assert len(password.encode("utf-8")) == 76
    assert len(password.encode("utf-8")) > 72


def test_no_silent_trim_or_casefold():
    assert password_bytes(" X ", CURRENT_INPUT_POLICY) != \
           password_bytes("x", CURRENT_INPUT_POLICY)
    assert password_bytes(" X ", CURRENT_INPUT_POLICY) != \
           password_bytes("X", CURRENT_INPUT_POLICY)


def test_invalid_surrogate_is_rejected():
    with pytest.raises(UnicodeEncodeError):
        password_bytes("abc\ud800", CURRENT_INPUT_POLICY)


def test_oversized_input_is_rejected_before_kdf():
    too_long = "🔒" * 2000   # Exceeds example byte cap.
    with pytest.raises(ValueError):
        password_bytes(too_long, CURRENT_INPUT_POLICY)


def test_unknown_policy_is_not_guessed():
    record = create_password_record("Vi du an toan!🔒")
    record["input_policy"] = "unknown-policy"
    assert not verify_password_record(record, "Vi du an toan!🔒")
```

**Test warning:** run very long cases only in resource-bounded test environments. Never let a service run unbounded KDF calls on megabyte inputs; HTTP body caps, hash concurrency limits, and rate limits are all necessary.

### 12.1. Bounded Metamorphic and Fuzz Testing

You can generate additional test data across Unicode code groups and verify:

1. `verify(hash(x), x)` returns true for `x` accepted by hash-creation policy.
2. If `NFC(x) == NFC(y)`, verifying `y` against a hash of `x` under NFC policy succeeds.
3. If post-normalization bytes differ, two passwords are never equated automatically.
4. Invalid or oversized inputs reject **before** the KDF without leaking secrets in errors.
5. Verify never generates a fresh salt, enforces new-password rules that alter the secret, or tries unbounded normalization versions.

Tests must bound case counts, input sizes, and work factors in test environments to avoid self-DoS. Fuzzing frameworks are helpful, yet **never fuzz production endpoints or real user data without authorization**.

## 13. Security Testing at HTML, SQL, Log, and Transport Boundaries

Characters like `'`, `"`, `<`, `>`, `&`, `;`, and `\` are not valid reasons to forbid passwords. Risk usually stems from **misusing data at processing boundaries**.

### 13.1. SQL Injection Is Not Solved by "Banning Quotes"

**Wrong:**

```python
# ANTI-PATTERN. Never concatenate passwords into SQL strings.
sql = "SELECT * FROM users WHERE email = '" + user_input + "'"
```

**Correct in principle:**

```python
# DB-API uses parameterized queries (syntax varies by driver).
cursor.execute(
    "SELECT password_hash, input_policy FROM users WHERE email = %s",
    (normalized_email,),
)
# Password enters only password_bytes() and the KDF library, never SQL text.
```

Password hashing and parameterized queries solve **two distinct risks**. Never try to "SQL-sanitize" a password by stripping quotes; that alters the password.

### 13.2. XSS and HTML Escaping Are Display Responsibilities

There is never a reason to render plaintext passwords in admin pages or logs. On input validation errors, messages should state only the **unmet condition** (e.g., size exceeds ceiling) without embedding the password in HTML. HTML escaping applies **when rendering data into HTML**, not as a transformation before hashing a password.

### 13.3. Protecting Data in Logging, Tracing, and Metrics

**Never write plaintext passwords, normalized forms, password hex bytes, intermediate hashes, peppers, or reset tokens** into logs/analytics. Even test failure messages printing `repr(password)` are sensitive if test data could originate from real environments.

A safe event might log only `event_id`, error category like `invalid_utf8`/`input_too_large`, policy version, and bounded processing time without secrets. Responses differing between existing and nonexistent accounts can also enable **account enumeration**.

## 14. Unicode in Registration, Login, Rehash, Change, and Password Reset

A strong test suite spans the **entire lifecycle**, not just one codec function.

| Step | What Must Be Guaranteed |
| --- | --- |
| **Registration** | Validate new password; choose explicit NFC/raw policy; generate fresh CSPRNG salt; hash with current KDF/cost; store metadata |
| **Login** | Use historical input policy, historical salt/cost; never auto-trim/lowercase; verify before MFA/session |
| **Password change** | Step-up/reauthentication per policy; check new password; create fresh hash/salt; never use old hash bytes as new password |
| **Password reset** | High-entropy, short-lived, single-use reset token; new password processed per current policy then hashed with fresh salt |
| **Rehash same password** | Only after successful verify; never auto-apply new normalization to legacy without migration decision; conditional update |
| **Legacy accounts** | Know encoding, normalization, bcrypt truncation, and historical algorithm; never guess variants in bulk |
| **MFA/step-up** | Do not treat password match alone as sufficient if MFA applies; require step-up before security-sensitive changes |

### 14.1. Migrating from Raw UTF-8 to NFC

Suppose a legacy system stores `raw_utf8_v0`. A user set the decomposed password `"e\u0301"`; logging in with composed `"\u00e9"` may be rejected by the old verifier. If the backend suddenly applies NFC to all accounts, verification behavior shifts, and **some passwords become accepted under the new policy that previously were not**.

A safer process:

1. **Determine the exact input policy version actually issued**, rather than guessing from hash timestamps when metadata provenance is untrusted.
2. Verify legacy credentials under the **old rule** first, using that hash's algorithm, salt, and cost.
3. When the user changes/resets their password, create the new secret under the **current policy** and save the new version.
4. If choosing to rehash on login to migrate normalization, **evaluate the change in accepted inputs**, UX compatibility, and risks beforehand, version explicitly, and test. Sometimes it is preferable to retain the old input policy for rehashed records until the user sets a new password.
5. Perform conditional updates so concurrent password changes are not overwritten. Never "change a user's password" by re-hashing an old hash.

### 14.2. Beware of Unicode Version Updates

Unicode libraries, OSes, and browsers update Unicode data over time. With normalization policies, test across runtime upgrades and document policies/versions affecting compatibility. Never assume all keyboards or devices emit identical bytes when users type identical-looking strings.

### 14.3. Avoid Timing Vulnerabilities and Resource Exhaustion

A login endpoint might return rapidly on malformed encoding yet take longer running Argon2id for an existing account. Evaluate this alongside generic responses, quotas, and timing models. Never run unbounded KDF work on invalid inputs just to equalize timing; prioritize size caps, rate limits, and KDF concurrency caps.

## 15. End-to-End Test Matrix for Production

| ID | Scenario | Expected Result |
| --- | --- | --- |
| U-01 | Register password with precomposed Vietnamese diacritics | Hash created and login succeeds |
| U-02 | Register decomposed, log in precomposed under NFC | Verifies true under shared NFC policy |
| U-03 | Legacy raw account enters different Unicode form | Behaves per historical policy, no auto-normalization |
| U-04 | Password with leading/trailing spaces | Not silently trimmed |
| U-05 | Tab, newline, NBSP | Preserved or explicitly rejected per new-password policy |
| U-06 | Non-BMP emoji and ZWJ emoji | Hashes/verifies cleanly without UTF-16/UTF-8 corruption |
| U-07 | Zero-width space, variation selector | Not auto-stripped on receipt/verification |
| U-08 | Bidi/RTL control and Arabic characters | Does not reverse logical code points or leak secret in UI |
| U-09 | Latin and Cyrillic confusables | Distinct scripts not auto-merged under NFC |
| U-10 | Fullwidth A and A under NFC/NFKC | Result matches exact policy form, no arbitrary conversion |
| U-11 | Quotes, ampersand, backslash, HTML chars | No SQL injection/XSS; handled as clean data |
| U-12 | JSON Unicode escape vs. literal Unicode | Identical value after proper parsing |
| U-13 | Literal backslash-u vs. real character | Two distinct passwords when bytes differ |
| U-14 | Malformed UTF-8 bytes / lone surrogate | Safe error returned; never substituted with another char |
| U-15 | Password containing NUL | Consistent API handling; no C-string truncation |
| U-16 | Password >72 bytes with new bcrypt | Explicitly rejected or suitable KDF chosen; no silent cut |
| U-17 | Legacy bcrypt truncated at 72 bytes | Compatible verification under controlled historical rule |
| U-18 | Password exceeding multi-byte technical ceiling | Blocked before KDF; no CPU/RAM exhaustion |
| U-19 | Two hashes of the same password | Random salt makes verifiers differ yet both verify true |
| U-20 | Wrong login with one special character altered | Login denied; generic response, rate limit |
| U-21 | Change Unicode password then log in again | Fresh hash/salt and current policy; old password invalid |
| U-22 | Reset Unicode password | Valid, single-use reset token; new hash after reset |
| U-23 | Cost-upgrade rehash concurrent with password change | Newer hash not overwritten by stale rehash |
| U-24 | Runtime/Unicode library upgrade | Canonical-equivalence regression suite re-run |
| U-25 | Login across mobile, desktop, and password manager | Consistent result per published policy |
| U-26 | Nonexistent account / legacy error | Does not leak state via body/status/clear timing |
| U-27 | User loses MFA while needing Unicode password change | MFA not bypassed; verified recovery flow used |
| U-28 | Logs/tracing/support screenshots during Unicode failure | Contain no passwords or sensitive tokens |

### 15.1. UX and API Testing Pattern

Run tests in an **authorized environment** with dedicated test accounts:

1. Create passwords containing combining marks, emojis, and controlled whitespace; save in a password manager.
2. Register on desktop and log in on mobile; test both pasting and direct typing.
3. Vary canonically equivalent forms (NFC) to verify policy compliance.
4. Test **non-equivalent** changes (adding spaces, changing case, swapping script) to confirm rejection.
5. Test change/reset, rehash, and MFA/step-up; verify audits store no passwords.
6. Simulate concurrent requests, DB/Unicode errors, rate limits, and pre-KDF memory bounds.

Never use real user passwords to reproduce bugs, never paste passwords into tickets, and never capture screenshots showing unmasked password fields without strict data controls.

## 16. Case Study: Valid Vietnamese Password Rejected

A platform stores Argon2id passwords properly salted. A user registers from their phone with a password containing `ắ`. The mobile frontend sends precomposed `"\u1eaf"`. A desktop input method sends `"a\u0306\u0301"`, looking identical. On login, the backend returns "Incorrect password."

The engineering team proposes:

**A.** Strip all Vietnamese diacritics and spaces at both registration and login to "avoid Unicode."

**B.** On every verification, try `trim()`, `lower()`, `NFD`, `NFC`, `NFKC`, and diacritic-stripped variants until one hash matches.

**C.** Determine the input policy used per record; for new records, pick an explicit normalization (e.g., NFC) and apply it consistently before hashing and verifying. For legacy accounts, verify under old rules, support change/reset via a secure flow, and plan a versioned migration.

**Option C is most appropriate.**

- A alters user secrets, collapses distinct passwords, and breaks compatibility.
- B makes verification accept **many unspecified variants**, increases KDF work, creates DoS/timing risks, and impairs security auditability.
- C fixes the root cause and preserves predictable password verification.

### Discussion Questions

1. If Argon2id and salts work properly, why can a user still get an "incorrect password" error?
2. How do code points, UTF-8 bytes, and grapheme clusters differ for the letter `ắ`?
3. Why shouldn't `NFC` and `NFKC` be swapped without a policy decision?
4. If legacy bcrypt truncated inputs at 72 bytes, how can users upgrade without getting locked out?
5. Why shouldn't `trim()` be called when processing passwords?
6. What tests should run when changing keyboards, browsers, or Unicode runtimes?
7. When a password contains `'` and `<`, where should SQL/XSS issues be fixed?
8. When migrating input policies, why store metadata and check for rehash/password-change conflicts?

## 17. Checklist and Self-Check Questions

- [ ] **Explicit, versioned input policy** applied consistently at hash creation and verification.
- [ ] Distinguishes UTF-8 bytes, Unicode code points, UTF-16 code units, and grapheme clusters.
- [ ] Tested NFC equivalence for Vietnamese and combining characters; understands NFKC consequences.
- [ ] Never silently `trim`s, `lower`s, `casefold`s, strips diacritics, converts whitespace, or drops invisible characters.
- [ ] Tested ASCII punctuation, spaces, newlines, tabs, NUL, emojis, ZWJ, bidi, NBSP, and malformed inputs.
- [ ] Tested directly across JSON/forms, desktop/mobile, password managers, and IME keyboards.
- [ ] Uses strict UTF-8 and payload/byte caps to prevent resource exhaustion.
- [ ] For Argon2id/bcrypt, uses `verify()`/`checkpw()` APIs rather than hashing with a fresh salt and comparing strings.
- [ ] For PBKDF2/scrypt, stores salt, cost, and input policy; compares verifiers with an appropriate primitive.
- [ ] Manages **bcrypt's 72-byte limit** per actual library version, never silently truncating new inputs.
- [ ] Legacy records use exact historical encoding/normalization, versioned migration, and avoid arbitrary multi-variant checks.
- [ ] Password change/reset creates a fresh salt/hash; rehashing requires successful verification and conditional update.
- [ ] Passwords never placed in URLs, SQL strings, HTML, logs, metrics, or tickets.
- [ ] API enforces rate limiting, KDF CPU/RAM quotas, generic error messages, MFA/step-up, and session protection.
- [ ] Tested race conditions, runtime/Unicode library upgrades, false positives, and user accessibility.

### Self-Answers

1. How do `len("🔒")` in Python, JavaScript UTF-16 length, and UTF-8 length differ?
2. Why does `"e\u0301"` differ from `"\u00e9"` before NFC yet match after NFC?
3. Does NFC turn fullwidth A into ASCII A? What about NFKC?
4. Why shouldn't zero-width joiners in emojis be stripped arbitrarily?
5. Why can 19 lock emojis exceed bcrypt's 72-byte limit despite being only 19 code points?
6. Why must historical input policy be preserved when verifying old hashes?
7. Should multiple normalization forms be tried until one hash matches?
8. Why can't "banning quotes" serve as SQL injection defense for passwords?
9. Does Unicode normalization change password strength or only representation equivalence?
10. Which layers beyond Unicode handling protect password hashing and login against online/offline attacks?

**Key takeaway:** **special character testing tests the correctness and security of the entire password transport and processing pipeline**, not just the hash function. Pick normalization explicitly (if used), UTF-8 encode consistently, preserve whitespace/characters per policy, enforce byte limits, and maintain legacy compatibility. Verify against the stored algorithm, salt, cost, and input policy; never alter passwords and try multiple variants. Combine properly configured Argon2id/scrypt/bcrypt/PBKDF2 with rate limiting, MFA, recovery, and session protection.

### References

- Unicode Consortium, [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/) — NFC, NFD, NFKC, NFKD, and equivalence rules.
- Unicode Consortium, [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme clusters and text segmentation.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, Unicode inputs, and authentication requirements (cross-check applicable version).
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, and input limits.
