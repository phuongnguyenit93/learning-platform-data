# Byte Truncation

**Byte truncation** is the practice of keeping only the leading bytes of a password or input data and discarding the rest. In password processing, this is not a harmless operation: if a system silently uses only a **prefix** of the password for verification, many strings that users consider different can become **the same secret to the server**. With **Unicode and UTF-8**, the risk is harder to spot because a single character can occupy multiple bytes, and the cut boundary can fall **in the middle** of one character's bytes.

The lesson **"Byte Truncation"** belongs to the **Unicode and Normalization** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It explains bytes, code points, and graphemes; the historical **72-byte limit of many bcrypt implementations**; the relationship between Unicode normalization and byte length; how to validate length **without truncating**; and how this integrates with **Argon2id, scrypt, bcrypt, PBKDF2**, salts, work factors, and legacy password record migration.

> **Principle:** Passwords must be verified over **the entire accepted value** under a consistent text-to-bytes conversion rule. If input exceeds a technical limit, **reject it explicitly** rather than slicing `password[:N]` or `password_bytes[:N]` and hashing as if it were complete.

## 1. What Does Truncation Mean?

Suppose an application decides to use only the first 8 bytes of input:

```text
Password A:  "abcdefgh-ORIGINAL"
Password B:  "abcdefgh-ATTACKER"
                           │
                 keep first 8 bytes
                           ▼
Truncated A: "abcdefgh"
Truncated B: "abcdefgh"
```

If both registration and login hash **only the first 8 bytes**, two passwords differing in their suffix are verified as the same value. This is **input equivalence caused by truncation**, not an attack breaking the collision resistance of Argon2id or bcrypt.

When the original password has 100 characters yet the system only uses 72 bytes, users may believe the remainder adds unpredictability; in reality, that portion **does not participate in verification** in silently truncating implementations.

### 1.1. Three Different Behaviors When Exceeding a Limit

| Behavior | Example | Assessment |
| --- | --- | --- |
| **Explicit rejection** | "Password exceeds supported size" and no hash is written | Acceptable if the limit is reasonable, consistent, and published |
| **Full acceptance** | Every valid byte of the password enters the KDF per the chosen protocol | Desirable when resource budgets allow |
| **Silent truncation** | Keeps `password_bytes[:72]` and discards the rest | **Unsafe** because distinct passwords become equivalent during verification |

Not every library with an input limit truncates; some **raise an error** if byte length exceeds the threshold. Therefore, determine the exact API contract and version of the library actually in use rather than inferring from the algorithm name.

## 2. "72 Bytes" Does Not Mean "72 Characters"

**Byte** is the length unit of the byte sequence fed into the cryptographic library. **Unicode code point** is the character-value unit. **Grapheme cluster** is the group of code points a user typically perceives as one displayed character. These three units can differ drastically.

| Illustrative Data | Code Points | UTF-8 Bytes | Notes |
| --- | ---: | ---: | --- |
| `A` | 1 | 1 | ASCII |
| Precomposed `é` (`U+00E9`) | 1 | 2 | One displayed character, two bytes |
| `e\u0301` (e + combining acute) | 2 | 3 | Usually renders like é |
| `🔐` | 1 | 4 | Non-BMP emoji |
| `🔐🔐🔐` | 3 | 12 | Three symbols yet 12 bytes |

With the 72-byte example:

```text
72 ASCII letters:   72 × 1 byte = 72 bytes
36 "é" characters:  36 × 2 bytes = 72 bytes (precomposed)
18 "🔐" emojis:     18 × 4 bytes = 72 bytes

Adding a 19th emoji:
  19 × 4 bytes = 76 bytes, exceeding 72 bytes
```

If the frontend permits "up to 72 characters" while the backend library only processes 72 **bytes**, passwords with many Vietnamese diacritics or emojis can exceed the threshold even while the UI reports them as valid.

### 2.1. Python Example: Inspecting Code Points and Bytes Together

```python
import unicodedata

examples = [
    "A",
    "\u00e9",       # precomposed é
    "e\u0301",      # e + combining acute accent
    "🔐",
    "🔐" * 19,
]

for value in examples:
    raw = value.encode("utf-8", errors="strict")
    print(
        "code_points=", len(value),
        "utf8_bytes=", len(raw),
        "nfc_bytes=", len(
            unicodedata.normalize("NFC", value).encode("utf-8")
        ),
    )

assert len("🔐" * 19) == 19
assert len(("🔐" * 19).encode("utf-8")) == 76
```

`len(password)` in Python typically counts **code points**, not UTF-8 bytes. In JavaScript, `String.length` counts **UTF-16 code units**, so for a single emoji it typically returns 2.

### 2.2. JavaScript/Node.js: Counting the Right Units

```javascript
const example = "🔐".repeat(19);
const units = example.length; // UTF-16 code units
const points = Array.from(example).length; // Unicode code points
const bytes = Buffer.byteLength(example, "utf8");

console.assert(units === 38);
console.assert(points === 19);
console.assert(bytes === 76);
```

In real code, the frontend may display character counters to guide users, but **the server must enforce** the length and byte-encoding policy under the exact defined protocol.

## 3. A Cut Boundary Can Fall Mid-UTF-8 Character

This is a hazard specific to **byte truncation**, not just "long passwords."

For example, suppose a password starts with **71 ASCII bytes**, followed by `é` (precomposed, 2 UTF-8 bytes), then a suffix:

```text
71 "A" chars    -> 71 bytes: 41 41 41 ... 41
"é"             ->  2 bytes: C3 A9
"-suffix"       -> multiple ASCII bytes

                        byte 72
                           │
                           ▼
... 41 41 41  C3 | A9 2D 73 75 66 66 69 78 ...
                  ^  cut at the 72-byte boundary
```

If only the first 72 bytes are kept, the final byte is `C3`: it is the **leading byte of an incomplete UTF-8 sequence**. The truncated result is no longer a valid UTF-8 string. Depending on the API:

- A hashing library accepting **arbitrary bytes** may still process this prefix as binary data.
- A component attempting to **decode back to UTF-8** may raise an error, substitute a replacement character, or behave differently by configuration.
- A system setting limits by **code points** instead of bytes will yield different outcomes.

**There is no universal standard mechanism to "truncate cleanly on character boundaries" for password hashing.** Cutting on a character boundary is still truncation and still leaves the password suffix unchecked. The right approach is **do not truncate**; if a cap is needed, reject the entire value exceeding the threshold.

### 3.1. Safe Byte Demonstration Without Hashing Real Passwords

```python
prefix = "A" * 71
full_bytes = (prefix + "é" + "-suffix").encode("utf-8")

assert len(prefix.encode("ascii")) == 71
assert full_bytes[71:73] == b"\xc3\xa9"

# ONLY illustrates broken behavior; NEVER use this slice for hashing.
wrongly_truncated = full_bytes[:72]
assert wrongly_truncated[-1:] == b"\xc3"

try:
    wrongly_truncated.decode("utf-8", errors="strict")
except UnicodeDecodeError:
    pass  # correct: prefix was split mid-UTF-8 character
else:
    raise AssertionError("Expected incomplete UTF-8 sequence")
```

In systems that may use bcrypt, even if the library treats truncated bytes as a valid binary sequence, **dropping the suffix** still destroys the security meaning of the password the user entered.

## 4. Bcrypt and the Historical 72-Byte Limit

Many traditional bcrypt implementations have an **effective limit of roughly 72 bytes** for password input. Some versions/libraries **ignore everything after 72 bytes**; other implementations **reject** overly long passwords instead of truncating. Some older bcrypt versions also have specific null-byte or byte-encoding rules: verify the **exact version and library that created the hash**.

### 4.1. Two Different Long Passwords Can Be Accepted Interchangeably

With a bcrypt implementation that **truncates to the first 72 bytes**:

```text
P1 = "x" × 72 + "GREEN"
P2 = "x" × 72 + "RED"

UTF-8(P1)[:72] = "x" × 72
UTF-8(P2)[:72] = "x" × 72

If bcrypt consumes only the first 72 bytes, given same salt and cost:
  bcrypt(P1) under that implementation == bcrypt(P2) under that implementation
```

This equivalence stems from **discarding input bytes**, not from two strings achieving a *cryptographic collision* in the full algorithm. A user might change the tail and believe the password changed, while the input actually processed by bcrypt remains identical.

With passwords containing multi-byte characters, the 72-byte boundary arrives much earlier than 72 code points; for example, **18 four-byte emojis** already consume 72 bytes. The 19th emoji and any suffix may be ignored in silently truncating implementations.

### 4.2. Never Silently Truncate in the Application

```python
# WRONG: manually reproducing truncation behavior.
legacy_style = password.encode("utf-8")[:72]

# WRONG: slicing by characters and hoping it fits the byte cap.
also_wrong = password[:72]
```

Never use either slice above to hash new passwords. If an organization must still use bcrypt for new accounts:

1. Verify the **actual byte-length contract** of the deployed library version.
2. Check length in bytes **before** calling bcrypt; never silently turn a long password into a shorter prefix.
3. If the library's limit is shorter than the long-password support mandated by policy, consider migrating to **Argon2id** or an evaluated alternative rather than imposing a harmful cap.
4. Provide a clear error when input is unsupported; test with multi-byte Unicode characters.
5. Never build a DIY "bcrypt + preliminary hash" by arbitrarily chaining two algorithms, as that introduces risks around encoding, null bytes, length, format, and auditing.

### 4.3. Can We Pre-Hash Before Bcrypt?

Some researched designs use **pre-hashing with proper domain separation and encoding** to handle long passwords before passing the result to bcrypt, or use **HMAC with a managed secret key** under a dedicated policy. However, this is not a change to improvise:

- `bcrypt(SHA256(password))` can handle **raw digests containing null bytes** differently across implementations and is incompatible with legacy bcrypt records.
- `bcrypt(base64(SHA256(password)))` is **a new protocol**, not plain password bcrypt; you must explicitly specify encoding, salt, length, version, and verify/rehash handling.
- If using a pepper/HMAC, you must manage the key separately from the database, design rotation, and handle key loss.

For new systems, using a **modern password hashing API** like Argon2id is typically simpler and easier to audit than bolting on layers to work around bcrypt's limit.

## 5. Unicode Normalization Changes Byte Length and Equivalence

**Unicode normalization** transforms a Unicode string into a standardized representation. For example, the same displayed character "é" can be represented by one precomposed code point or two code points (`e` plus combining acute accent).

```text
Unnormalized:
  "é"         U+00E9         UTF-8 C3 A9       (2 bytes)
  "e" + "́"    U+0065 U+0301  UTF-8 65 CC 81    (3 bytes)

NFC:
  both representations above typically normalize to U+00E9
```

When applying a normalization form, **byte length can change**. That affects length validation and sometimes shifts the **72-byte boundary position** of a legacy bcrypt implementation.

### 5.1. Common Forms

| Form | General Meaning | Notes for Password Use |
| --- | --- | --- |
| **NFC** | Canonical normalization favoring precomposed forms where available | Can make two equivalent Unicode forms produce the same byte sequence |
| **NFD** | Canonical decomposition | Can increase code point/byte counts for some characters |
| **NFKC** | Compatibility decomposition then composition | Can merge characters **differing in representation/meaning**; evaluate cautiously |
| **NFKD** | Compatibility decomposition | Also alters many representations beyond canonical equivalence |
| **No normalization** | Preserves exact string/bytes supplied after policy encoding | Requires strict consistency between create and verify |

**There is no rule "always use NFC" or "always use NFKC" for every password system.** Choose the Unicode policy based on authentication specifications and product compatibility requirements, especially when legacy hashes exist. If the active policy requires normalization, perform it **before byte-length checks and before the KDF**, using the exact same rule for creation and verification.

### 5.2. Python Example of Byte Count Changes

```python
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert a != b                  # two distinct code point sequences
assert a.encode("utf-8") != b.encode("utf-8")
assert len(a.encode("utf-8")) == 2
assert len(b.encode("utf-8")) == 3

assert unicodedata.normalize("NFC", a) == (
    unicodedata.normalize("NFC", b)
)
```

In the UI, the two strings look identical; if registration uses the first form while login transforms to the second, verification fails when the two paths feed **different bytes** into the KDF.

### 5.3. Never Alter Password Meaning Automatically

The following operations are not harmless normalization:

```python
# Never apply blindly to user passwords:
password = password.strip()
password = password.lower()
password = password.replace(" ", "")
```

Leading/trailing spaces, uppercase, lowercase, and Vietnamese diacritics may be an intentional part of the user's secret. If an application strips them, two distinct passwords can be **collapsed into one**. **Do not apply username/email normalization rules to passwords** merely because they share the `str` type.

## 6. Safe Processing Order When Creating Password Hashes

The order must be specified as a stable **input protocol**, not left to ad-hoc code:

```mermaid
flowchart TD
    A[Receive password from request over TLS] --> B[Cap request/body size and validate data type]
    B --> C[Apply defined Unicode policy if any]
    C --> D[Encode UTF-8 per contract]
    D --> E{Valid byte size?}
    E -->|No| F[Reject explicitly, no truncation]
    E -->|Yes| G[Check new-password policy and breached list]
    G -->|Fail| F
    G -->|Pass| H[Password KDF with fresh salt and proper cost]
    H --> I[Store encoded hash + profile metadata in DB]
```

In practice, you can optimize by rejecting oversized requests before normalization, but the decision on **whether a password meets the byte-length limit** must be evaluated on the string **actually passed into the password KDF** after published transformations.

### 6.1. Two-Tier Policy: Supporting Long Passwords and Preventing DoS

A typical design includes:

- **Minimum threshold** under clear rules to discourage short/easily guessed passwords.
- **Technical maximum byte ceiling** large enough to support passphrases and password managers, yet protecting parsers/KDFs from huge inputs.
- **Guarantee of no silent truncation** in any layer: gateway, serializer, application, hashing library, or wrappers.

An educational example might allow up to **4096 UTF-8 bytes** for an Argon2id path, though this is **not a universal standard for every product**. Limits must reflect infrastructure, algorithms, libraries, Unicode policy, and organizational requirements. Never copy bcrypt's 72-byte limit as a universal cap for all algorithms.

### 6.2. The Backend Is the Final Decision-Maker

The frontend may display character counts or overly-long warnings, yet users or adversaries can bypass JavaScript. The backend must:

1. Reject HTTP bodies exceeding the designed size.
2. Apply the same Unicode policy at every creation/verification point.
3. Check **post-policy UTF-8 byte count**, not just UI character count.
4. Never lose the tail of a password to `VARCHAR(n)`, field lengths, or slicing functions.
5. Separate invalid-password errors from KDF/DB errors, never falling back to a weak hash.

## 7. Python Example: Versioned Byte Conversion Without Truncation

For illustration, an application defines two **input profiles**:

- `utf8-raw-v1`: converts the user-supplied string directly to UTF-8 bytes, no normalization.
- `utf8-nfc-v1`: normalizes to NFC first, then converts to UTF-8 bytes.

These two profiles can produce **different bytes** for the same string, so profile information must be tracked/retained per policy and during migration. Do not blindly try multiple profiles for an account without a compatibility roadmap and security review.

```python
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class InputProfile:
    name: str
    unicode_form: str | None
    max_utf8_bytes: int


PROFILES = {
    "utf8-raw-v1": InputProfile("utf8-raw-v1", None, 4096),
    "utf8-nfc-v1": InputProfile("utf8-nfc-v1", "NFC", 4096),
}


def prepare_password_bytes(password: str, profile_name: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Expected password text")
    profile = PROFILES.get(profile_name)
    if profile is None:
        raise ValueError("Unsupported password input profile")

    # Normalize only when explicitly specified by the profile.
    normalized = (
        unicodedata.normalize(profile.unicode_form, password)
        if profile.unicode_form is not None
        else password
    )

    # 'strict' never silently replaces unrepresentable characters.
    try:
        raw = normalized.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode input") from exc

    if len(raw) > profile.max_utf8_bytes:
        raise ValueError("Password byte length exceeds supported limit")
    # Return ALL bytes, never use raw[:N].
    return raw


demo_composed = "\u00e9" * 30
demo_decomposed = "e\u0301" * 30

assert prepare_password_bytes(
    demo_composed, "utf8-nfc-v1"
) == prepare_password_bytes(demo_decomposed, "utf8-nfc-v1")
assert prepare_password_bytes(
    demo_composed, "utf8-raw-v1"
) != prepare_password_bytes(demo_decomposed, "utf8-raw-v1")
```

**Example limitations:** `max_utf8_bytes=4096` is illustrative only. When verifying historical passwords, respect the **limits and profile in effect when the record was created**; do not impose a new policy that locks out older accounts. You must also check that new passwords meet minimum length, are not on a breached list, and do not impose abnormal KDF load.

### 7.1. Never "Fix" Input with `errors="ignore"`

```python
# WRONG: drops invalid bytes/characters on the password creation path.
unsafe = password.encode("utf-8", errors="ignore")

# Can change the user's secret without notice.
```

Likewise, `errors="replace"` or a decoder inserting replacement characters can collapse two distinct inputs into one byte sequence. Password processing needs a **strict, consistent** contract or a very explicitly defined transformation profile.

## 8. Argon2id Practice: Hash All Accepted Bytes

Example using `argon2-cffi` (`python -m pip install argon2-cffi`). Parameters are **illustrative only**, not meant to be copied verbatim to production; benchmark RAM, CPU, latency, and concurrent KDFs.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


argon2_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, illustrative only
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_credential(password: str) -> dict[str, str]:
    profile_name = "utf8-nfc-v1"
    raw = prepare_password_bytes(password, profile_name)
    # New-password policy and breached-password checks run beforehand.
    encoded = argon2_hasher.hash(raw)  # generates fresh salt
    return {
        "scheme": "argon2id",
        "input_profile": profile_name,
        "encoded_hash": encoded,
    }


def verify_credential(password: str, record: dict[str, str]) -> bool:
    if record.get("scheme") != "argon2id":
        raise ValueError("Unsupported password hashing scheme")

    # Never guess profile based on user's language or characters.
    raw = prepare_password_bytes(password, record["input_profile"])
    try:
        argon2_hasher.verify(record["encoded_hash"], raw)
        return True
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # This is a data/verify error, NOT a wrong password.
        raise
```

In production, **validate record structure and resource limits** before calling verify. Never accept huge `m/t/p` or arbitrary profiles from a request; records are server-controlled with a scheme/profile allowlist and migration rules. `argon2_hasher.verify` returns True or raises an exception depending on API version; pin the library and test behavior on the actual version used.

**Important note:** An Argon2id PHC string stores salt, cost, version, and digest; it **does not itself record** whether the app applied NFC beforehand. If input normalization is part of the protocol, store or determine the **input profile** via trusted metadata outside the hash, rather than treating the `$argon2id$` prefix as sufficient to know how input bytes were produced.

### 8.1. Why Can Two Identical-Looking Passwords Verify Differently?

If an account was created under `utf8-raw-v1`, then `"\u00e9"` and `"e\u0301"` are two distinct byte sequences. If created under `utf8-nfc-v1`, both typically become the same NFC bytes. Either choice can be valid if **intentionally designed and consistent**; the bug is changing rules midstream without versioning.

### 8.2. Do Not Run Multiple KDFs to "Try Every Normalization"

If every login tries raw, NFC, NFKC, and bcrypt truncation to find a match, the system can:

- Increase RAM/CPU costs and the DoS attack surface.
- Create unintended accepted password variants.
- Make account migration logic ambiguous, hard to audit, and hard to classify mismatches.
- Perpetuate weak legacy formats indefinitely.

Instead, dispatch a single **verifier from verified profile/scheme metadata**. Compatibility exceptions should only exist during an approved migration window, with scoped accounts, monitoring, and a retirement date.

## 9. Changing Passwords: The Boundary Between Legacy and New Policy

When an app previously used truncating bcrypt, a stored record may not prove that **the entire long password the user typed** participated in the hash. If the user enters:

```text
Old password entered:   72-byte prefix + long suffix
Old bcrypt verifier:    checked only the 72-byte prefix
```

When verification matches under the legacy rule, the system only knows that **the secret actually inspected by the legacy verifier** matches the record. It should not claim the user has proven knowledge of the entire suffix ignored by the old implementation.

### 9.1. Why Can't Old Hashes Be Fixed Automatically?

Password hashes are one-way: you cannot read the database and recover full passwords to generate new Argon2id hashes. Especially if bcrypt truncated the suffix, bytes **omitted from the old hash** cannot in principle be derived from the record.

Appropriate migration paths, depending on risk:

1. **Clearly identify historical formats/bcrypt versions** and the exact byte-encoding/normalization rules actually used.
2. During transition, verify strictly with approved, controlled legacy verifiers; **never alter input or truncate arbitrarily** across endpoints.
3. Once a verification provides sufficient assurance, require the user to **choose a new password** under a non-truncating policy; MFA/step-up may be required before changing credentials.
4. Generate **Argon2id or current KDF** over the full profile-normalized new password, with a **fresh salt**, current cost, and full metadata.
5. Use transactions/compare-and-swap to update the hash and credential version; revoke sessions per policy and retire the legacy branch as planned.
6. If legacy verification cannot be trusted or the format is no longer reliable, use a **password reset flow** with independent recovery proof.

A truncated bcrypt record cannot be "length-upgraded" by swapping `$2b$` to `$argon2id$`, editing the cost in the string, or hashing the **old hash** and pretending it equals knowing the original password.

### 9.2. Do Not Apply New Minimum Policies Before Verifying Legacy Credentials

Suppose new policy requires a long, non-breached password, yet an older account holds a short password that was valid when created years ago. If login **rejects before verifying simply because length misses the new threshold**, the account can lose its ability to log in and upgrade.

Distinguish:

- **Current login input:** enforce technical size limits and verify per the stored profile/scheme.
- **New passwords on registration/change/reset:** apply full current policy, including length, breach screening, and anti-truncation.

If policy requires forcing a change because an old password is weak or suspected compromised, place the upgrade in an **explicit authentication/recovery step**, rather than falsely calling the old password "incorrect" just because it is short.

## 10. Comparing Algorithms Through the Lens of Byte Truncation

| Algorithm | Behavior Related to Input Length | What to Verify |
| --- | --- | --- |
| **bcrypt** | Many older implementations process at most ~72 bytes; some reject rather than truncate | API/version, byte encoding, legacy record behavior |
| **Argon2id** | Lacks the same historical 72-byte rule; handles byte inputs per API | Resource bounds, Unicode profile, `m/t/p` cost, and library |
| **scrypt** | Accepts password bytes in many APIs; no 72-byte bcrypt rule | Salt, `N/r/p`, `dklen`, memory/cost, encoding |
| **PBKDF2-HMAC** | Byte/PRF-based KDF; no 72-byte bcrypt rule | Iteration count, PRF, salt, how framework converts password to bytes |
| **Plain MD5/SHA-256** | Fast hash, accepts arbitrary bytes | **Unsuitable for password storage**, despite lacking a 72-byte cutoff |

Never replace bcrypt with `SHA256(password)` to "solve the length limit": a fast general-purpose hash lets an adversary with the database guess offline easily. Choose Argon2id or a suitable password KDF with a salt and benchmarked work factor.

### 10.1. Can Salts and Work Factors Fix Truncation?

**No.** If the app drops the suffix before hashing, the KDF sees only the prefix:

\[
\operatorname{KDF}(\operatorname{truncate}_{72}(P),S,\text{cost}).
\]

Salt `S` isolates records and defeats precomputed tables; the work factor makes each guess more expensive. Yet **two distinct passwords sharing the truncated prefix still supply the exact same input** to the KDF for that salt/cost.

### 10.2. Hash Encoding Is Not Password Length

A bcrypt string typically has 60 characters in common formats; an Argon2id PHC string can be longer and embeds salt/cost. That is the **encoded hash length**, not the original password length. Never use `VARCHAR(60)` for every format and truncate records, and never infer password length from the character count of a stored hash.

## 11. Truncation, Normalization, and Account Risk

Three transformations can create **password equivalence classes**:

1. **Truncation:** all passwords sharing a prefix up to the cut boundary are treated identically.
2. **Normalization:** two Unicode representations may be defined to unify into the same byte sequence.
3. **Unintended edits:** trimming/lowercasing/diacritic stripping can merge passwords intended to be distinct.

Equivalence from **published, properly chosen normalization** is not necessarily a bug; it can improve compatibility for Unicode inputs. By contrast, equivalence from **silent truncation** violates user intent and reduces secret distinguishability.

### 11.1. Public Responses and Internal Logs

For new-password creation exceeding the byte limit, the server can return a generic message:

> "The password exceeds the supported size. Please choose a shorter password that remains unique and hard to guess."

Never say "The system will use only the first 72 bytes" and accept it anyway; that legitimizes unsafe behavior. For legacy account logins, error messages must avoid revealing whether the account exists or uses bcrypt; operationally, still distinguish `UNSUPPORTED_INPUT`, `LEGACY_FORMAT`, `PASSWORD_MISMATCH`, and `KDF_ERROR`.

Never log passwords, encoded hashes, password fingerprints, peppers, or reset tokens in logs/traces to debug byte length. You may log **error codes, allowed profiles/schemes, and safe length buckets** if consistent with privacy policy, while avoiding tying exact lengths to emails/accounts in broadly visible observability tools.

### 11.2. Difference Between Length Checks and Brute-Force Controls

Pre-KDF input caps prevent **giant requests** from exhausting RAM/CPU. Rate limiting/backoff curbs high-volume online password guessing. Argon2id/scrypt/bcrypt/PBKDF2 make offline guessing after hash leaks expensive. **All three layers** are required; never treat character limits as a substitute for rate limiting or proper password hashing.

## 12. DoS Risks and Processing Order

Unicode and byte-length checks also carry cost:

- Decoding a request body can allocate copies in RAM.
- Normalizing a massive string can burn CPU/memory.
- UTF-8 encoding can allocate additional buffers.
- Argon2id/scrypt hashing typically consumes substantial RAM per call.

Therefore:

1. **Cap the HTTP body** before parsing untrusted data.
2. **Bound input type and raw length** before normalization to block unbounded input.
3. **Normalize per the defined profile**, without running multiple variants per request.
4. **Measure byte length post-transform** and reject entirely if oversized.
5. **Apply rate limits and admission control** before the KDF, capping concurrent hash calls.
6. Never fall back to MD5/SHA-256 or automatically lower cost under overload.

### 12.1. Illustrative RAM Budget

If Argon2id is configured with `memory_cost=65536 KiB` (around 64 MiB) and 16 hashes run concurrently, working RAM from parameters alone approaches:

\[
16\times64\ \text{MiB}=1024\ \text{MiB}=1\ \text{GiB}.
\]

Excluding runtime, request buffers, and overhead. This is an **educational estimate**, not a mandatory production setting. Even when passwords are only tens of bytes long, hashing concurrency must be bounded because memory cost is substantial.

### 12.2. Do Not Block Legitimate Users Over Byte vs. Code Point Differences

An app showing "maximum 72 characters" in a form while the backend rejects over 72 bytes confuses Vietnamese-speaking users. Display limits in **the true unit** or choose UX suitable for long passwords; avoid overly short limits, pick a fitting algorithm, and support password managers/paste/autofill.

## 13. Testing Byte Boundaries and End-to-End Compatibility

Do not test only 72-character ASCII strings. Verify **diverse Unicode representations** and validate the full pipeline from request to database:

| Data/Scenario | What to Confirm |
| --- | --- |
| 71, 72, and 73 ASCII bytes | No silent truncation; exact behavior at boundary |
| 18 `🔐` emojis (72 bytes) | Counted accurately in bytes, not treated as 18 bytes |
| 19 emojis (76 bytes) | If 72-byte limit applies, rejected rather than truncated |
| 71 ASCII bytes + `é` (2 bytes) | Not sliced between two UTF-8 bytes |
| Precomposed `é` vs. combining `e\u0301` | Matches the chosen raw/NFC input profile |
| Strings with leading/trailing spaces | Not silently trimmed |
| Composite emojis and modifiers | Graphemes not confused with code points/bytes |
| JavaScript `String.length` vs. backend UTF-8 | UI and server declare/enforce consistently |
| Older truncating bcrypt version | Specific behavior identified; never create new accounts with it |
| Newer bcrypt version rejecting long input | Classified per contract, not treated as mismatch |
| Argon2id hash after migration | Verifies all bytes of new password; fresh salt and accurate metadata |
| DB hash truncated by undersized column | Storage error detected; never "fix" hash from unverified password |
| KDF/DB failure or library upgrade | Fail closed; never swap profile or fall back to weak algorithm |
| Two concurrent password-change requests | CAS/credential version prevents overwrites |
| Huge request | Blocked before normalization and KDF; contents not logged |

### 13.1. Illustrative Unit Test for the 72-Byte Boundary

```python
def test_unicode_byte_boundaries() -> None:
    ascii_72 = "x" * 72
    ascii_73 = "x" * 73

    assert len(ascii_72.encode("utf-8")) == 72
    assert len(ascii_73.encode("utf-8")) == 73
    assert len(("🔐" * 18).encode("utf-8")) == 72
    assert len(("🔐" * 19).encode("utf-8")) == 76

    # Truncation shown solely to prove the bug; NEVER use for hashing.
    a = ("x" * 72 + "-first").encode("utf-8")
    b = ("x" * 72 + "-second").encode("utf-8")
    assert a != b
    assert a[:72] == b[:72]


def test_input_profile() -> None:
    composed = "\u00e9"
    decomposed = "e\u0301"
    assert (
        prepare_password_bytes(composed, "utf8-nfc-v1")
        == prepare_password_bytes(decomposed, "utf8-nfc-v1")
    )
    assert (
        prepare_password_bytes(composed, "utf8-raw-v1")
        != prepare_password_bytes(decomposed, "utf8-raw-v1")
    )
```

### 13.2. What Must Integration Tests Prove?

Use **synthetic passwords**, never real accounts:

1. Create a long password with varying trailing characters, generate a new hash under the non-truncating protocol, and verify **only the registered password** verifies.
2. Store the full encoded hash in the DB and read it back without altering bytes/characters.
3. Run verification using the exact Unicode profile used at creation.
4. Confirm overly long inputs **are rejected**, writing no account or password update.
5. For legacy bcrypt, verify actual historical library/version behavior, then test the migration/reset path.
6. Verify no passwords, raw bytes, or encoded hashes appear in logs, traces, URLs, or telemetry.

Do not trigger real OOMs in production to test limits; use test doubles and controlled benchmark environments.

## 14. Scenarios and Analysis

### Scenario A: 72 Vietnamese Characters

The frontend allows up to 72 **characters**. A user enters 60 accented multi-byte characters. The backend uses a bcrypt version that processes only 72 **bytes**.

**Analysis:** UI and KDF caps measure different units. Part of the suffix may be dropped unknowingly. Check post-encoding byte length, never create new hashes with truncation, and consider an algorithm better suited to long passwords.

### Scenario B: Two Passwords Differing at the End

A user has a 90-byte passphrase. They alter letters in the last 10 bytes to "change their password"; an old bcrypt system processes only the first 72 bytes.

**Analysis:** If the first 72 bytes stay identical, the input bcrypt actually uses **does not change**. The user thinks their password changed, yet to the old verifier both values are equivalent. Design new password changes under a non-truncating profile and handle legacy records carefully.

### Scenario C: Slicing Mid-UTF-8 Byte

An application takes the first 72 bytes of a string containing 71 `A`s followed by `é`. The rest is dropped.

**Analysis:** Byte `C3` of `é` is kept while byte `A9` is dropped, creating an invalid UTF-8 prefix. Never "repair" this by decoding with replacement characters; reject or process the full password under a valid protocol.

### Scenario D: Adding NFC Breaks Old Accounts

Previously the server hashed raw UTF-8. An update adds `unicodedata.normalize("NFC", password)` before verify for all accounts without storing profiles.

**Analysis:** Passwords in decomposed forms can produce different bytes than before. Preserve verification logic per the old record's actual profile or use controlled recovery/rehash; never switch Unicode policy globally and treat all mismatches as forgotten passwords.

### Scenario E: Artificially Low Byte Limit in a New App

A new system uses Argon2id yet copies bcrypt's 72-byte cap into its validator. Users cannot set long passphrases even though Argon2id lacks that traditional bcrypt limit.

**Analysis:** Bcrypt's limit is not a universal KDF rule. Pick a technical limit suited to the stack's real capacity, support long passwords, and protect load with rate limits and concurrency caps.

### Scenario F: Truncating Before Breached-Password Screening

An app checks the breached-password list on the first 72 bytes, while hashing the full string down another path. Long values with different suffixes get screened inconsistently.

**Analysis:** Screening, policy, and KDF must share **one input-processing rule**. Never truncate bytes to "optimize" breached-password checks. For new passwords, process the full value per profile, check policy, and store the matching hash.

### Scenario G: Password Change and Race Condition

Two requests concurrently verify an old bcrypt hash and prepare new Argon2id hashes from two different passwords.

**Analysis:** Beyond avoiding truncation, use **compare-and-swap / credential versioning** on write. Only the request still matching the verified credential state may update; a late request must never overwrite using stale verification state.

## 15. Non-Truncating Design Checklist

- [ ] Distinguish **bytes, Unicode code points, grapheme clusters, and UTF-16 code units**, especially for Vietnamese diacritics and emojis.
- [ ] Explicitly specify the **Unicode input profile** for creation and verification; if normalization is used, apply consistently and version it.
- [ ] Check the byte length of the **exact byte sequence fed into the KDF**, after policy-defined transformations.
- [ ] **Never silently truncate** passwords by bytes, characters, graphemes, or `VARCHAR(n)`.
- [ ] When exceeding technical limits, reject the entire value with an appropriate message; never hash a prefix.
- [ ] Support long passwords/passphrases; do not copy bcrypt's 72-byte limit onto every algorithm.
- [ ] For legacy bcrypt, verify actual version/encoding/truncation history; never assume all libraries match.
- [ ] Never ad-hoc pre-hash/wrap bcrypt to bypass the byte cap.
- [ ] Use Argon2id/scrypt/bcrypt/PBKDF2 per policy with **unique salts**, benchmarked work factors, and full encoded hashes.
- [ ] Never treat salts or strong KDFs as a fix for input-layer truncation.
- [ ] Separate **new-password creation** policy from **legacy credential** verification; maintain a safe migration/reset path.
- [ ] Protect HTTP/body boundaries, cap Unicode processing, rate limit, and cap concurrent KDF calls.
- [ ] Distinguish input errors, mismatches, invalid hashes, and KDF/DB errors; **fail closed** when verification fails.
- [ ] Never log passwords, raw bytes, hashes, peppers, tokens, or secret info in requests/debug/APM.
- [ ] Test 71/72/73 bytes, mid-UTF-8 boundaries, composed/decomposed Unicode, emojis, legacy bcrypt, DB round-trips, and concurrent password changes.

**Conclusion:** **Byte truncation** is an input-processing flaw that can make **many distinct passwords equivalent** before hashing. With Unicode, a user can type few characters yet many bytes, or hit a cut right in the middle of a UTF-8 character. Define encoding/normalization clearly, **never silently drop suffix bytes**, enforce technical limits by rejecting oversized inputs, and test boundaries thoroughly. Combined with **Argon2id/scrypt/bcrypt/PBKDF2, unique salts, work factors, rate limiting, and legacy hash migration**, your system will verify **the exact secret the user actually supplied** while reducing guessing risks.
