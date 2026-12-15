# Normalization

A user sets a password with Vietnamese diacritics on their phone, then types the exact same "visually identical" characters on a laptop and fails to log in. The bug does not necessarily lie in Argon2id, bcrypt, or the database: two strings can render identically yet be represented by **different sequences of Unicode code points and UTF-8 bytes**. Password hashing operates on input in byte form; if the application does not clearly define the conversion, the same password as perceived by the user can yield two incompatible password verifiers.

**Normalization (Unicode normalization)** is the process of converting a Unicode string into a consistently defined representation, such as **NFC**, so that **canonically equivalent** strings share the same form before being encoded into bytes and passed to a password KDF. Normalization is **not** lowercasing, stripping whitespace, turning all lookalike characters into a single character, or increasing password strength.

The lesson **"Normalization"** belongs to the **Unicode and Normalization** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module aims at storing and verifying passwords resiliently against offline guessing; distinguishing password hashing from standard encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, cost tuning, hash upgrades, and protecting the login flow. This lesson explains **where normalization sits in the pipeline**, how to select a policy, its impact on entropy and compatibility, and how to implement and migrate without breaking stored password verifiers.

## 1. Three Layers to Distinguish: Visible Characters, Code Points, and Bytes

When typing a password, the user sees *characters* on screen. However, the program processes at least three layers:

1. **Grapheme cluster** — a unit of text the user typically perceives as one character; it may consist of multiple code points.
2. **Unicode code point** — an abstract unit denoted like `U+00E9` or `U+0301`.
3. **Byte encoding** — the method converting code points into bytes for cryptographic functions, typically **UTF-8**.

For example, the letter `é` can be represented in two ways:

| Representation | Code Point Sequence | UTF-8 in Hex | What the User Sees |
| --- | --- | --- | --- |
| Composed | `U+00E9` (LATIN SMALL LETTER E WITH ACUTE) | `C3 A9` | é |
| Decomposed | `U+0065 U+0301` (e + COMBINING ACUTE ACCENT) | `65 CC 81` | é |

The two cells in the last column may render **nearly identically**, depending on the font and OS. Yet when comparing bytes, `C3 A9` differs from `65 CC 81`.

Vietnamese has similar cases:

```text
Visible character: "ắ"

Representation 1: U+1EAF
  LATIN SMALL LETTER A WITH BREVE AND ACUTE

Representation 2: U+0061 U+0306 U+0301
  'a' + COMBINING BREVE + COMBINING ACUTE ACCENT

Initial UTF-8 of the two representations differs;
NFC of both representations collapses to the same code point sequence.
```

**Consequence for password hashes:** given the same salt and Argon2id parameters, two different byte sequences generally produce two different derived values. When a library uses a random salt per hash, two new verifier strings also differ even for the **same** password; therefore, never compare two verifier strings directly to conclude whether user inputs match or differ.

### Length Depends on How You Count

| Python Expression | Value for `"é"` | Value for `"e\u0301"` |
| --- | --- | --- |
| `len(text)` — code points in `str` (for this data) | 1 | 2 |
| `len(text.encode("utf-8"))` — UTF-8 bytes | 2 | 3 |
| Visible grapheme clusters | Typically 1 | Typically 1 |

Python's `len()` is not a general-purpose grapheme cluster counter. A multi-component emoji, composite character, or sequence with a *zero-width joiner* can contain many code points while rendering as one symbol. In other systems, string `length` may be measured in **UTF-16 code units** rather than code points.

## 2. The Four Unicode Normalization Forms

Unicode Standard Annex #15 (UAX #15) defines four normalization forms:

| Form | Name | Core Behavior | Intuitive Example |
| --- | --- | --- | --- |
| **NFD** | Canonical Decomposition | Splits characters into **canonically** decomposed representations | `é` → `e` + combining acute accent |
| **NFC** | Canonical Decomposition, followed by Composition | Canonically decomposes, then recomposes when a canonical composite form exists | `e` + combining acute accent → `é` |
| **NFKD** | Compatibility Decomposition | Also decomposes **compatibility** equivalents | Fullwidth character `Ａ` → `A` |
| **NFKC** | Compatibility Decomposition, followed by Composition | Compatibility decomposes, then recomposes | `Ａ` → `A`; ligature `ﬃ` → `ffi` |

Example:

```text
Input string                     NFC             NFD             NFKC
---------------------------------------------------------------------------
"é" (U+00E9)                   "é"             "e\u0301"       "é"
"e\u0301"                      "é"             "e\u0301"       "é"
"Ａ" (FULLWIDTH LATIN A)       "Ａ"             "Ａ"             "A"
"ﬃ" (LATIN LIGATURE FFI)      "ﬃ"             "ﬃ"             "ffi"
```

**NFC and NFD preserve canonical equivalence**; **NFKC and NFKD** additionally merge compatibility differences that users in some contexts intend to keep distinct. That is why NFKC should not be chosen arbitrarily for passwords just because it "normalizes more."

### What NFC Can and Cannot Do

- **Can do:** two canonically equivalent strings, such as `U+00E9` and `U+0065 U+0301`, produce the same NFC output.
- **Cannot do:** turn all **visually similar** characters into a single character. A Latin `a` and a similar-looking letter from another alphabet remain distinct.
- **Cannot do:** change `Password` to `password` — that is *case folding* or lowercasing, **not NFC**.
- **Cannot do:** automatically remove leading/trailing whitespace — `strip()` is not Unicode normalization.
- **Does not guarantee:** two identical-looking inputs will always share bytes if the difference does not fall under canonical equivalence.

**Normalization is not a "sanitize all weird characters" pass.** If a system wants to handle control characters, invisible characters, bidi controls, or large byte counts, it must have an independent, published, and tested policy; never silently strip arbitrary characters during password creation or verification.

## 3. Why Do Many Password Policies Choose NFC?

The goal of normalization in password verification is to reduce cases where **the same canonical string** is treated as two different passwords due to keyboard, OS, or text storage differences.

For instance, a user creates a password from an accented sequence entered in decomposed form on device A. At login on device B, the keyboard sends the precomposed character. If both flows do:

```text
receive Unicode string
    -> NFC entire string
    -> UTF-8
    -> password KDF with stored salt/params
```

then the two canonically equivalent representations yield **the same input byte sequence for the password KDF**.

NIST SP 800-63B recommends using **NFC** when accepting Unicode passwords prior to hashing. This is a well-founded design decision, yet **systems already operating under a different policy cannot switch to NFC without accounting for historical data**.

NFC is useful because:

1. It resolves common **canonical equivalence** cases with combining marks.
2. It does not broadly collapse compatibility characters like NFKC, thus altering the password space less.
3. It has standardized, widely supported APIs, such as `unicodedata.normalize("NFC", ...)` in Python.
4. It is **idempotent**: applying NFC again to an already-NFC string leaves it unchanged.

**There is no "mandatory NFC" rule for every legacy system.** If data has been hashed as **raw UTF-8** for years, blindly applying NFC during verification will cause some valid passwords to stop matching. You must **version the input policy** and perform a controlled migration.

## 4. The Right Pipeline: Normalize Before Hashing, Never Edit Stored Hashes

A password hasher processes byte data. Salts and work factors must be managed by the cryptographic library; normalization is an **input preparation step before calling the KDF**.

```mermaid
flowchart TD
    A[User enters Unicode password] --> B[Server receives input over HTTPS/TLS]
    B --> C[Check type, size limits, and policy]
    C --> D[Apply NFC per input_policy]
    D --> E[Consistently UTF-8 encode]
    E --> F[Password KDF: Argon2id/scrypt/bcrypt/PBKDF2]
    F --> G[Verifier: algorithm, salt, cost, hash]
    G --> H[(DB: verifier + input_policy_version)]
```

At **password creation** (registration, change, reset), generate a new random salt and a new verifier. At **verification**:

- Read the **input transformation policy bound to the verifier**; do not infer it from "today's default."
- Apply the exact normalization/encoding used when **that specific verifier was created**.
- Use the `verify()` API with the stored salt/cost/algorithm; never generate a new salt to compare hash strings.
- After a successful verification, you may rehash using the new policy and a fresh salt following a migration workflow.

**Never edit a stored hash string to claim it is "normalized."** An Argon2id hash of `NFD bytes` cannot become a hash of `NFC bytes` merely by changing a label or editing the salt. To change preprocessing, you need a **verified candidate password** or an authenticated password reset flow.

## 5. Normalization Is Part of the Verifier Contract

A self-describing password verifier such as an Argon2id PHC string may contain:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

The `<...>` segments are placeholders, not an executable verifier. This string specifies the **algorithm, version, cost, salt, and hash**, yet **does not indicate whether the application applied NFC before hashing**. Software able to parse PHC does not automatically know what Unicode policy was used at the application layer.

The application can store **separate metadata**:

| Field | Example | Role |
| --- | --- | --- |
| `password_verifier` | Argon2id PHC string | KDF and verification parameters |
| `input_policy` | `utf8-nfc-v1` | How Unicode password text is converted to input bytes |
| `password_algorithm` (if needed) | `argon2id` | Selects library verifier; usually present in PHC |
| `credential_version` | `8` | Prevents concurrent update races during rehash/change |
| `password_changed_at` | Timestamp | Tracks actual **password changes** |

Note: `input_policy` is **distinct from** Argon2's `v=19`, distinct from `m,t,p` costs, and distinct from database schema version. Do not stuff arbitrary metadata into the PHC string if the library does not support that format.

A project may define:

```text
utf8-raw-v0:  Unicode string -> UTF-8 (no normalization)
utf8-nfc-v1:  Unicode string -> NFC -> UTF-8
```

These are **application-defined policy names**, not official Unicode identifiers. When records lack metadata, never assume all records were created under the new policy.

## 6. Do Not Confuse Password Normalization with Username Normalization

Emails, usernames, display names, and passwords are **data types with different semantics**.

| Data Type | Typically Needed | Do Not Carry Over From Other Types |
| --- | --- | --- |
| Email/username | Lookup rules, uniqueness, case/Unicode policy per product and relevant standards | Do not apply email `lower()`, `strip()` directly to passwords |
| Display name | UI formatting, search, visual spoofing controls | Do not treat display policy as an authentication secret |
| Password | Respect the user-chosen secret string; NFC if policy specifies, consistent UTF-8, strong KDF | Do not auto-trim, casefold, strip accents, or delete invisible characters |
| Recovery code | Random data per the token's own alphabet/encoding | Do not apply password Unicode normalization to random tokens |

Example:

```text
Password 1: " Secret "
Password 2: "Secret"

NFC(Password 1) != NFC(Password 2)

Password 3: "ABC"
Password 4: "abc"

NFC(Password 3) != NFC(Password 4)
```

If an application silently runs `.strip().lower()` on passwords, multiple distinct secrets are unintentionally treated as equivalent. That reduces the number of distinct values an attacker has to try in some cases and creates confusion when users rely on uppercase letters or spaces.

## 7. NFKC, Case Folding, and Accidentally Collapsing Passwords

NFKC goes beyond canonical equivalence: it can replace compatibility characters with their standard forms.

```text
String A: "ＡBC"  (first A is FULLWIDTH LATIN CAPITAL A)
String B: "ABC"   (first A is ASCII A)

NFC(A)  != NFC(B)
NFKC(A) == NFKC(B)

String C: "ﬃ"    (ligature U+FB03)
String D: "ffi"

NFC(C)  != NFC(D)
NFKC(C) == NFKC(D)
```

For passwords, this represents a **trade-off between secret space and usability**:

- Merging compatibility characters can make some input methods more convenient.
- However, it also turns two strings the user believes are distinct into **the same KDF input secret**.
- Switching from raw or NFC to NFKC can render some historical passwords **unverifiable** without a compatibility plan.
- Combining `NFKC` with `casefold()` arbitrarily collapses uppercase/lowercase distinctions as well; this is not default NFC behavior.

**Practical recommendation:** for new systems accepting Unicode, evaluate an explicit **NFC** policy and avoid arbitrary compatibility/case/whitespace transformations. If a specific standard or protocol mandates another profile, follow that profile **uniformly from registration through verification**, version it explicitly, and test user impact.

## 8. Python: Observing NFC, NFD, NFKC, and UTF-8 Bytes

The following example **uses only the Python standard library**. It lets you directly observe code point and byte differences without connecting to a database or hashing library.

```python
import unicodedata


def inspect(label: str, value: str) -> None:
    codepoints = [f"U+{ord(ch):04X}" for ch in value]
    utf8_hex = value.encode("utf-8").hex(" ")
    print(
        f"{label}: repr={value!r}, codepoints={codepoints}, "
        f"utf8={utf8_hex}, len={len(value)}, bytes={len(value.encode('utf-8'))}"
    )


composed = "\u00e9"        # é
decomposed = "e\u0301"     # e + combining acute accent
inspect("composed", composed)
inspect("decomposed", decomposed)

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
assert unicodedata.normalize("NFD", composed) == decomposed

# Vietnamese case:
vietnamese_composed = "\u1eaf"  # ắ
vietnamese_decomposed = "a\u0306\u0301"
assert vietnamese_composed != vietnamese_decomposed
assert unicodedata.normalize("NFC", vietnamese_composed) == (
    unicodedata.normalize("NFC", vietnamese_decomposed)
)

# Compatibility normalization and case sensitivity:
fullwidth = "\uff21"  # Ａ
ascii_a = "A"
assert unicodedata.normalize("NFC", fullwidth) != ascii_a
assert unicodedata.normalize("NFKC", fullwidth) == ascii_a
assert unicodedata.normalize("NFC", "ABC") != (
    unicodedata.normalize("NFC", "abc")
)

print("NFC canonical equivalence: PASS")
```

Takeaways from the program:

1. **Visual similarity to the human eye** does not prove identical bytes.
2. **NFC turns two canonically equivalent strings into the same input**.
3. **NFKC also collapses fullwidth/compatibility characters**, so it cannot be treated as the same policy as NFC.
4. **NFC remains case-sensitive**.

In Python, `str.encode("utf-8")` with the default `strict` error handler rejects Unicode data invalid for UTF-8, such as lone surrogate code points. In web systems, clearly define how JSON/form decoders handle encoding and errors; do not silently replace invalid characters with replacement marks and continue authenticating.

## 9. Argon2id Example: Consistent Normalization at Registration and Login

One implementation pattern is to **enforce the input policy at the application layer before calling the password hasher**. The high-level `argon2-cffi` API accepts `str` and encodes it as UTF-8; pass the **normalized string** to both `hash()` and `verify()`, rather than doing one-off handling across different endpoints.

```python
from dataclasses import dataclass
from enum import Enum
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


NFC_POLICY = "utf8-nfc-v1"
LEGACY_RAW_POLICY = "utf8-raw-v0"
LAB_MAX_PASSWORD_BYTES = 4096  # Illustrative LAB limit, not a universal standard.


class UnsupportedInputPolicy(Exception):
    pass


class InvalidPasswordInput(Exception):
    pass


@dataclass(frozen=True)
class StoredCredential:
    verifier: str
    input_policy: str
    credential_version: int


@dataclass(frozen=True)
class VerificationResult:
    matched: bool
    replacement_verifier: str | None = None
    replacement_policy: str | None = None


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, example configuration only.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def prepare_password(password: str, *, policy: str) -> str:
    if not isinstance(password, str):
        raise InvalidPasswordInput("invalid input type")

    if policy == NFC_POLICY:
        prepared = unicodedata.normalize("NFC", password)
    elif policy == LEGACY_RAW_POLICY:
        prepared = password
    else:
        raise UnsupportedInputPolicy("unsupported credential policy")

    # Check actual bytes; do not strip(), lower(), or casefold().
    try:
        byte_length = len(prepared.encode("utf-8", errors="strict"))
    except UnicodeEncodeError as exc:
        raise InvalidPasswordInput("invalid Unicode input") from exc

    if byte_length > LAB_MAX_PASSWORD_BYTES:
        raise InvalidPasswordInput("input exceeds LAB limit")
    return prepared


def create_credential(password: str) -> StoredCredential:
    prepared = prepare_password(password, policy=NFC_POLICY)
    return StoredCredential(
        verifier=hasher.hash(prepared),  # Random salt from library.
        input_policy=NFC_POLICY,
        credential_version=1,
    )


def verify_and_plan_upgrade(
    candidate: str,
    saved: StoredCredential,
) -> VerificationResult:
    # Policy is read from the stored record, not from the client request.
    try:
        prepared = prepare_password(candidate, policy=saved.input_policy)
    except (UnsupportedInputPolicy, InvalidPasswordInput):
        return VerificationResult(matched=False)

    try:
        hasher.verify(saved.verifier, prepared)
    except VerifyMismatchError:
        return VerificationResult(matched=False)
    except (InvalidHashError, VerificationError):
        # Corrupted verifier differs from password mismatch; never fall back to SHA-256.
        # Real systems must log sanitized technical incident codes.
        return VerificationResult(matched=False)

    # Only when VERIFY SUCCEEDS may input policy or cost be upgraded.
    upgrade_needed = (
        saved.input_policy != NFC_POLICY
        or hasher.check_needs_rehash(saved.verifier)
    )
    if not upgrade_needed:
        return VerificationResult(matched=True)

    normalized = prepare_password(candidate, policy=NFC_POLICY)
    return VerificationResult(
        matched=True,
        replacement_verifier=hasher.hash(normalized),
        replacement_policy=NFC_POLICY,
    )


# Example:
# saved = credentials_repo.read(user_id)
# result = verify_and_plan_upgrade(password_input, saved)
# if result.matched and result.replacement_verifier is not None:
#     credentials_repo.compare_and_swap_replace(
#         user_id=user_id,
#         expected_version=saved.credential_version,
#         new_verifier=result.replacement_verifier,
#         new_input_policy=result.replacement_policy,
#     )
# If matched: proceed to MFA, session controls, risk policy, and login.
```

### Security and Operational Limitations of the Code

- This is **illustrative code**, not a complete login endpoint. Production also requires account enumeration protection, rate limiting, KDF concurrency caps, MFA, sessions, auditing, cost benchmarking, and dependency handling.
- `LAB_MAX_PASSWORD_BYTES` is a resource-safety limit **for the example only**; evaluate against usage standards and password types. Do not set a low limit that rejects valid long passphrases while still protecting requests/KDFs from oversized data.
- The example assumes **all verifiers are Argon2id**. If legacy bcrypt, scrypt, or PBKDF2 exist, use an **approved dispatcher** that reads the algorithm identifier/format and true parameters; never feed a bcrypt hash directly into Argon2's `PasswordHasher.verify()`.
- You must **validate the format/cost** of the verifier before invoking the KDF within CPU/RAM budgets. A record with abnormal `m`/`t` must not cause the server to allocate unbounded memory.
- The `input_policy` string comes from **trusted DB metadata**. Do not let the client send `input_policy=legacy` to force arbitrary server-side processing.
- `VerificationError` may encompass non-mismatch errors. The demo returns a generic result externally; real systems must distinguish internal error codes and monitor them.
- `compare_and_swap_replace` is a hypothetical API that must **update verifier and input_policy in the same transaction**, check credential version, and not overwrite a recent password change.
- **Login rehash is not a password change**: do not update `password_changed_at` or clear forced-change flags when only upgrading normalization/cost for an already-verified password.

## 10. Migrating from a Non-Normalizing Legacy System

This is the hardest scenario: historically, the system passed `password.encode("utf-8")` directly to the password hasher without normalization.

Suppose a user previously set a decomposed string:

```text
Historical password (raw UTF-8):
    "e\u0301" -> bytes 65 CC 81

Password user enters next on another device:
    "é"       -> bytes C3 A9

If verified RAW:
    C3 A9 does not match the verifier created from 65 CC 81.

If verification is silently switched to NFC without changing the verifier:
    NFC("e\u0301") -> C3 A9
    Also fails to match the RAW verifier of 65 CC 81.
```

### Safe Migration Plan

1. **Inventory actual past policies** using release records, design docs, and valid tests; do not assume all old records are raw solely from age.
2. **Attach input policy metadata from trusted provenance** when determinable. If uncertain, do not change the policy or try arbitrary normalizations until a password matches.
3. **For legacy records**, verify strictly the way the verifier was originally created, with the same algorithm/cost/salt and encoding.
4. **After a successful verify**, apply the new NFC policy to the **verified password** and generate a new verifier with a fresh salt and current parameters.
5. **Atomically store the new verifier and `input_policy`** using CAS/credential version; prevent a login rehash from overwriting a concurrent password change.
6. **Test multi-node rollouts**: every node serving logins must understand both old and new input policies before the app starts writing new-policy records.
7. **For accounts that cannot verify** because the exact byte sequence cannot be reproduced, use an owner-authenticated password reset flow; never recover by bypassing verification.

```mermaid
flowchart TD
    A[Read credential and input_policy] --> B{Stored policy?}
    B -->|utf8-nfc-v1| C[NFC candidate then verify]
    B -->|utf8-raw-v0| D[RAW UTF-8 candidate then verify]
    B -->|Unknown/unsupported| E[Fail closed / controlled recovery]
    C --> F{Match?}
    D --> F
    F -->|No| G[Generic rejection; brute-force controls]
    F -->|Yes| H{Policy/cost needs upgrade?}
    H -->|Yes| I[NFC candidate then new hash with new salt]
    I --> J[CAS: store verifier + policy in one transaction]
    H -->|No| K[Proceed to MFA and session management]
    J --> K
```

### Should We Try Both RAW and NFC on Every Login?

Trying every normalization style sounds like a compatibility fix, but carries real risks:

- Increases the number of KDF calls per request, raising CPU/RAM cost and DoS exposure.
- Allows inputs to succeed even when they **differ from the rule at verifier creation**, silently expanding the equivalent secret set.
- Makes it hard to reason about why a login succeeded and hard to version across library upgrades.
- Masks corrupted metadata or ambiguity across deployment generations.

**The default path should dispatch according to the known policy for each verifier.** If a legacy system truly lacks metadata and must preserve compatibility, any fallback branch must be designed from concrete evidence, strictly bounded, separately security-approved, tested, and given a sunset plan; never use "when unsure, try every algorithm/normalization until one matches" as an ad-hoc fix.

## 11. Bcrypt and the 72-Byte Limit in a Unicode World

Traditional bcrypt typically has a **72-byte input limit**. Some historical implementations truncate data beyond 72 bytes, while other libraries/versions reject overly long inputs with an error; applications must not assume all bcrypt implementations behave identically.

Common pitfall:

```text
24 simple emoji characters, 4 UTF-8 bytes each:
    24 × 4 = 96 bytes > 72 bytes

A password with 72 visible "characters"
    DOES NOT necessarily have 72 bytes.
```

NFC sometimes aligns bytes for canonically equivalent forms and changes the byte count compared to decomposed forms, yet it **does not solve bcrypt's 72-byte limit**. Never rely on NFC to guarantee that an arbitrary password fits within 72 bytes.

If a new system supports Unicode and long passphrases, **Argon2id** is generally more flexible with configurable memory and time. If a legacy system still uses bcrypt:

- Know the exact library/variant and how it handled long inputs when hashes were created.
- Never silently truncate to 72 bytes in new application code.
- Never arbitrarily pre-hash with SHA-256 before bcrypt without an explicit design/format and compatibility review; pre-hashing can introduce encoding/input issues.
- During migration, verify using the actual legacy policy; once verified, transition to the current algorithm/policy with a new salt.

For scrypt and PBKDF2, likewise store full parameters such as `N,r,p` or PRF/iterations/output length. **Normalization does not replace the KDF**, and work factors cannot compensate for preprocessing bugs that unintentionally collapse distinct passwords.

## 12. Normalization and Breached-Password Screening (Blocklists)

If a system checks whether a new password appears on a common/breached list, it must define **which password representation is looked up**:

```text
Application selects NFC_POLICY.

Registration/password change:
    candidate
      -> NFC
      -> check blocklist per policy
      -> hash via KDF from the same NFC string

Login:
    candidate
      -> read verifier's input_policy
      -> process per historical policy
      -> verify
```

If the blocklist checks **raw input** while the KDF processes **NFKC** into another string, an attacker or user could slip a compatibility form past the blocklist that normalizes into a common password. Conversely, with NFC, ensure the blocklist check and the hashed value are **consistent**. Screening policy may include product-defined variations, but must not contradict actual preprocessing.

**Privacy note:** an external lookup service must not receive plaintext passwords unless the architecture permits it. Approaches such as local blocklists or range queries must be evaluated separately; in a SHA-1 range query model for breached password checks, SHA-1 **must never be used as the password verifier**.

Do not log rejected passwords "to inspect later." Do not send passwords or full bytes/digests to analytics, APM, or session replay tools.

## 13. Password History and Determining "Duplicate" Passwords

When a user changes their password, a product may forbid reusing old passwords. Because random salts differ, **comparing verifier strings** cannot tell whether two passwords have the same content.

To check:

1. Determine the **input policy of each current or historical verifier**.
2. Apply that policy to the **candidate password**.
3. Call `verify(history_verifier, prepared_candidate)` with the stored algorithm/parameters.
4. If matched, enforce the reuse policy; otherwise continue through configured limits.

With multiple history verifiers mixing `utf8-raw-v0` and `utf8-nfc-v1`, **never apply a single new normalization across all of them** and conclude the password was unused. However, each check can incur a memory-hard KDF cost: bound the number of history records, resource cost, supported legacy libraries, and concurrent verifications.

Allowing two canonically equivalent forms to become the same password under NFC can change "previously used" results compared to a raw system. **That is a meaningful policy change**, not just a display tweak.

## 14. Confusables, Invisible Characters, and Bidi Are Not Fully Solved by NFC

Unicode has character classes that can cause confusion in the UI:

| Situation | What Can Happen | How to Handle |
| --- | --- | --- |
| **Confusable / homoglyph** | Two characters in different scripts look alike | Do not auto-convert them into the same password; review UI and threat model |
| **Zero-width joiner / non-joiner** | String contains hard-to-see characters affecting graphemes | Do not silently strip; consider warnings or an explained policy |
| **Bidi control** | Visual display order can differ from storage order | Control safe display; clearly notify if characters are restricted |
| **Variation selector / emoji sequence** | One symbol has multiple representations | Test keyboards, devices, and Unicode passwords; do not assume NFC merges all forms |
| **Different whitespace** | Space, non-breaking space, and other space characters are not always equivalent | Do not trim/replace all "whitespace" without an explicit policy |
| **Invalid characters at UTF-8 boundary** | Decoder may error or replace with U+FFFD | Reject bad encoding consistently; do not silently alter secrets |

NFC **is not a phishing detector**. For instance, usernames may need confusable checks to curb impersonation, yet that is a policy for **identifiers/display**, not something to apply automatically to passwords in ways that reduce distinct secrets.

If password managers generate complex strings or passphrases use rich Unicode, systems should **support accurate and consistent input** instead of showing vague errors like "invalid weird characters." Multilingual IME and accessibility needs must be tested in practice.

## 15. Registration, Login, Change, and Recovery Must Share One Contract

A frequent bug is each endpoint handling input differently:

| Endpoint | Mistake | Correct Behavior |
| --- | --- | --- |
| **Register** | Frontend calls `NFC`, backend hashes raw without policy | Backend enforces authoritative policy and stores metadata |
| **Login** | Backend calls `strip()` then NFC while register only did NFC | Use exact policy bound to the created verifier |
| **Password change** | Checks blocklist on raw, hashes normalized | Check consistently per policy; new verifier gets new policy |
| **Password reset** | Uses a separate validation module that skips normalization | Same new-password creation rules as register |
| **Admin-assisted recovery** | Staff sets a "temporary password" that gets trimmed/casefolded | Use secure password-setting flow; never send plaintext over support channels |
| **Mobile SDK** | Applies different normalization than backend or alters characters on copy/paste | Backend is source of truth; client avoids silent mutation |
| **Legacy login** | Defaults to NFC for old raw hashes | Dispatch by historical `input_policy`; migrate after verify |

**The authoritative normalization point should live inside the server-side authentication component**, or a shared library layer used by all credential creation/verification paths. Clients may display input hints, yet **must never be the sole authority deciding normalization**: clients can be modified, buggy, or out of sync.

```mermaid
flowchart LR
    A[Web signup] --> P[Server password input policy]
    B[Mobile signup] --> P
    C[Password change] --> P
    D[Password reset] --> P
    P --> E[NFC + UTF-8 + approved KDF]
    E --> F[(Credential DB: verifier + policy)]
    G[Web/Mobile login] --> H[Read per-record input policy]
    H --> I[Apply stored policy + verify]
    F --> H
    I --> J[Optional CAS rehash to current policy]
```

## 16. Unicode Versions and Compatibility Over Time

Unicode normalization includes stability guarantees to prevent already-normalized strings from changing meaning as the Unicode standard expands. Even so, real-world applications should track:

- The Unicode database version used by the runtime; in Python, `unicodedata.unidata_version`.
- Differences across libraries/OSes if components do not share the same standard implementation.
- **New or previously unsupported characters**, along with differing decoder/encoder edge cases.
- The name/version of the **application input policy**, which also encompasses byte caps, transform ordering, and invalid-Unicode handling; this is critical metadata beyond the Unicode version itself.
- Specific canonical equivalence and compatibility tests across library upgrades.

A Python version upgrade should not be treated as a reason to automatically **rehash every verifier** or declare all passwords changed. Only when there is a real change to the input policy should evidence-backed versioning/migration be designed; otherwise, preserve compatibility.

An **already-NFC** string normalized again remains the same string. However, `trim → NFKC → casefold` is completely different from `NFC`, and if an application changes that pipeline, it must not hide the change under the same `input_policy=NFC` label.

## 17. Resource Safety, Length Limits, and Error Messages

Both Unicode normalization and KDFs carry costs. An attacker can send huge payloads or thousands of combining marks to force the server to process/buffer large data and then run expensive password hashing.

Countermeasures:

1. **Cap HTTP request size** and decode safely before allocating large strings.
2. **Apply application-layer byte caps** under a policy allowing sufficiently long passphrases; check code point vs. UTF-8 byte differences rather than relying on `len()` alone.
3. **Enforce limits before KDF execution** across signup, login, reset, password change, and dummy verification.
4. **Rate limit and cap KDF concurrency** per source/account/tenant and global server budget; Argon2id/scrypt can consume significant RAM, while bcrypt/PBKDF2 can cause CPU exhaustion.
5. **Avoid redundant repeated normalization** in middleware; centralize in one authoritative pipeline with unit tests and profiling.
6. **Never log plaintext or normalized passwords**, even in error paths. Avoid logging `repr(password)` or code point arrays of real user passwords in telemetry.
7. **Return sufficiently generic errors on verify failure** so account existence, normalization type, or algorithm is not leaked. Distinguish internal causes (malformed verifier, unsupported policy, dependency error) for monitoring.

A policy **banning combining characters out of DoS fear** can unfairly harm many languages. Measure and enforce resource bounds before deciding to block an entire character class.

## 18. Normalization Test Suite

A test suite should verify correctness, compatibility, and defenses. Use **synthetic test vectors**, never placing real passwords into test reports.

| Test | Input | Expected |
| --- | --- | --- |
| Canonical equivalence | `"\u00e9"` and `"e\u0301"` | Identical code points/bytes after NFC |
| Vietnamese stacked marks | `"\u1eaf"` and `"a\u0306\u0301"` | Equivalent after NFC |
| NFKC compatibility | `"Ａ"` and `"A"` | Differ under NFC, equal under NFKC |
| Ligature | `"ﬃ"` and `"ffi"` | Not merged by NFC |
| Case sensitivity | `"ABC"` and `"abc"` | NFC does not make them equal |
| Whitespace | `" Secret "` and `"Secret"` | NFC does not trim |
| Idempotence | `NFC(NFC(x))` | Equals `NFC(x)` |
| Strict UTF-8 | String containing lone surrogate | Not silently replaced with replacement char |
| Legacy RAW | Raw verifier from `"e\u0301"` | Raw verifies true; direct NFC on old hash must not match |
| Post-match migration | Legacy raw verifies true | New NFC hash, atomic CAS update of verifier + policy |
| Login mismatch | Legacy raw hash from decomposed, composed candidate | No unbounded fallback attempts |
| No password change on rehash | Same verified secret | `password_changed_at` and forced-change flag untouched |
| Bcrypt 72-byte | Multiple emojis or multi-byte chars | No silent truncation, matches library behavior |
| Post-normalization blocklist | Input canonically equivalent to blocked value | Check outcome matches policy |
| Unknown input policy | `utf8-mystery-v99` | Fail closed, no default fast hash |
| Concurrent password change | Login rehash racing with change | CAS does not overwrite newer credential |
| Unicode version rollout | Two nodes with different library versions | Tested vectors; consistent policy and readability |
| Long combining sequence | Payload exceeding designed limits | Rejected before KDF, no OOM |

### Python Unit Tests for Normal Forms

```python
import unicodedata


def normalized_utf8(value: str) -> bytes:
    return unicodedata.normalize("NFC", value).encode("utf-8")


def test_canonical_equivalence():
    assert normalized_utf8("\u00e9") == normalized_utf8("e\u0301")
    assert normalized_utf8("\u1eaf") == normalized_utf8("a\u0306\u0301")


def test_nfc_does_not_casefold_or_trim():
    assert normalized_utf8("ABC") != normalized_utf8("abc")
    assert normalized_utf8(" Secret ") != normalized_utf8("Secret")


def test_compatibility_is_not_canonical():
    assert normalized_utf8("\uff21") != normalized_utf8("A")
    assert unicodedata.normalize("NFKC", "\uff21") == "A"


def test_idempotence():
    sample = "a\u0306\u0301"
    once = unicodedata.normalize("NFC", sample)
    twice = unicodedata.normalize("NFC", once)
    assert once == twice
```

These unit tests verify **Unicode transformations**, not that an entire authentication system is secure. You also need integration tests covering password KDFs, DB transactions, migration, rate limiters, MFA, and corrupted verifier handling.

## 19. Applied Scenarios

### Scenario A — Vietnamese Entered from Two Keyboards

A user creates an accented password on one device, and another device sends the decomposed representation of the same string.

**Analysis:** if the new system consistently applies NFC before Argon2id, the two canonically equivalent forms produce the same KDF input. If the legacy verifier used raw UTF-8, verify under the old policy first before rehashing; never edit hashes directly in the DB.

### Scenario B — Normalizing Only at Registration

Registration code calls `unicodedata.normalize("NFC", password)`, while login code passes the raw string to bcrypt.

**Analysis:** this is an asymmetry bug. Move normalization into a shared password input policy layer, store metadata, and apply the exact same policy at creation and verification.

### Scenario C — Backend Lowercases All Passwords

To "help users avoid typos," the system runs `password.lower().strip()`.

**Analysis:** this transformation differs from NFC, collapses distinct secrets, and harms compatibility. Do not apply username normalization rules to passwords; only make changes per an analyzed, published, and fully migrated policy.

### Scenario D — NFKC Makes Fullwidth Password Collide with ASCII

A user treats `ＡBC` and `ABC` as two different passwords, yet the system uses NFKC.

**Analysis:** NFKC merges the two values. Choose NFC if appropriate for requirements and avoid unintentionally erasing compatibility distinctions; if NFKC was deployed historically, version/migrate rather than changing silently.

### Scenario E — Bcrypt and Long Multi-Emoji Passwords

The frontend counts 30 characters, while legacy backend bcrypt handles at most 72 bytes or rejects depending on the version.

**Analysis:** Unicode code point/grapheme counts do not equal UTF-8 bytes. Check library behavior and avoid silent truncation; consider Argon2id for new policy and migrate legacy properly.

### Scenario F — Password Manager Copies an Invisible Character

A user enters a string with an invisible character; the UI looks identical to the string without it.

**Analysis:** NFC does not strip invisible characters by default; do not auto-`strip()`, instead support input verification or policy-based prompts/checks. Never print raw passwords to logs for debugging.

### Scenario G — Two Mobile App Generations Use Different Policies

The old app sends raw Unicode, the new app applies NFKC, and the backend uses NFC; logins succeed inconsistently.

**Analysis:** the backend must be the authoritative normalizer; clients must not silently transform passwords. Test data across keyboards, apps, and Unicode versions.

### Scenario H — Hash Upgrade Overwrites a Changed Password

Login reads a legacy raw verifier and starts rehashing to NFC. Meanwhile, the user changes their password on another device.

**Analysis:** update `verifier` and `input_policy` with CAS/versioning. A stale rehash must **never** overwrite the newer password.

### Scenario I — Unknown Whether an Old Hash Was Normalized

The system imports a set of verifiers from another platform without knowing whether they used RAW, NFC, or NFKC.

**Analysis:** locate trustworthy migration/audit provenance and run compatibility checks; never try all normalizations/KDFs against user requests to guess. If provenance cannot be proven and verified safely, use an authenticated reset flow.

### Scenario J — Blocklist and Password Hasher Disagree

The blocklist runs on the raw password, while the password hasher applies NFKC and merges two compatibility passwords into a common breached value.

**Analysis:** check the blocklist against the effective input actually hashed. Never treat arbitrary normalization as a substitute for breached-password screening.

## 20. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming visually identical means identical bytes | Cross-device login mismatches | Understand code points/UTF-8, NFC when chosen by policy |
| Using fast `SHA-256(password)` to handle Unicode | Still vulnerable to offline guessing | Unicode normalization **and** a dedicated KDF are separate layers |
| Normalizing only at registration | Login fails for decomposed strings | Share input policy across all paths |
| Switching raw → NFC DB-wide without rehash | Historical verifiers fail new inputs | Verify legacy, rehash after success |
| Not storing input policy/version | Unknown how hash was derived | Per-credential metadata and controlled rollout |
| Auto-`lower()/strip()/casefold()` | Unintentionally merges secrets | No transformations outside approved policy |
| Using NFKC without evaluating compatibility | Adds potentially unwanted equivalent strings | Distinguish canonical vs. compatibility; favor NFC analysis |
| Treating confusables as canonical equivalence | Misunderstands Unicode NFC scope | NFC only for canonical equivalence; separate UI/security policy |
| Checking `len(password)` for bcrypt 72-byte limit | UTF-8 has multi-byte characters | Check byte count and library-specific behavior |
| Hashing again on login and comparing strings | Fresh salt makes verifiers differ | Use `verify()` reading the stored salt |
| Editing cost/algorithm/normalization tag of old hash | Breaks verification | Derive new verifier from verified password |
| Unbounded multi-normalization fallback | Extra work factor, login confusion/DoS | Dispatch by policy; approved migration |
| Logging `repr(password)` to debug Unicode | Leaks plaintext and sensitive bytes | Use synthetic test vectors, minimal error codes |
| Letting client decide normalization | Differences across devices/versions | Authoritative server, cross-platform tests |
| Login rehash overwrites password change | Locks user out or restores old password | CAS on credential version |

## 21. Pre-Deployment Checklist

| Question | Completion Signal |
| --- | --- |
| Is an explicit input normalization policy defined? | E.g. `utf8-nfc-v1`, transformation order documented |
| Are canonical equivalence and compatibility distinguished? | No confusion between NFC and NFKC/strip/casefold |
| Is policy applied server-side for register/login/change/reset? | All credential paths share one implementation |
| Is UTF-8/decoder used with a defined error mode? | No silent byte/character replacement on bad data |
| Is `input_policy` stored with the verifier? | Exact hash-creation transform can be reproduced per record |
| Is normalization separated from algorithm/version/cost? | Separate metadata with format contract |
| Is legacy data protected when policy changes? | Verify legacy first, rehash new via CAS |
| Are unknown/unsupported legacy policies handled? | Fail closed, authenticated recovery, no guessing |
| Are trim/lower/casefold on passwords avoided? | No unintended secret transformation outside policy |
| Is byte length checked separately from code point length? | Long Unicode/passphrases supported, no silent bcrypt truncation |
| Is blocklist checked against policy-matched input? | Common passwords do not bypass screening via alternative forms |
| Are Vietnamese Unicode, combining marks, emojis, and confusables tested? | Clear unit/integration test vectors |
| Are multiple devices and runtime/Unicode versions tested? | Readable/verifiable across nodes, no font/IME surprises |
| Is OOM/CPU DoS from huge inputs and KDFs mitigated? | Payload cap, KDF concurrency, rate limit |
| Are passwords/normalized values kept out of logs? | No leaked plaintext, verifiers, or input bytes |
| Are hash upgrades racing with password changes handled? | CAS never overwrites newer credentials |
| Is user and support Unicode guidance documented? | Honest explanations, never ask users to send passwords for debugging |

## 22. Key Takeaways

- **Passwords are Unicode data before becoming KDF input bytes.** Visually identical strings can differ in code points and UTF-8, especially with Vietnamese diacritics.
- **NFC merges canonically equivalent representations**, such as precomposed characters and base letters with combining accents. **NFKC also merges compatibility characters**, and is not a default drop-in replacement for NFC.
- **Never equate normalization with lowercasing, casefolding, trimming, or confusable filtering.** Those transformations can turn distinct user secrets into the same secret.
- **Apply the same server-controlled input policy across registration, login, password change, and reset**, storing metadata/version alongside the password verifier.
- **Never change normalization of historical hashes by editing metadata.** Verify under the old policy, then rehash from the verified password into the new policy with a fresh salt and CAS update.
- **Unicode normalization does not replace password hashing.** Properly configured Argon2id/scrypt/bcrypt/PBKDF2, random salts, work factors, and MFA/rate limiting remain essential.
- **Character count does not equal byte count**; watch bcrypt 72-byte behavior, multi-byte characters, resource bounds, and error messages that do not leak secrets.

### References

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): definitions of NFC, NFD, NFKC, NFKD, and normalization stability.
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters and user-perceived character boundaries.
- [Unicode Technical Standard #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): security considerations for confusables and exploitable Unicode characters.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): Unicode password policies, NFC, verifier protection, and authentication.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, and rehashing.
- [Python — unicodedata](https://docs.python.org/3/library/unicodedata.html): `normalize()` API and Python's Unicode database version.
- [Python — str.encode](https://docs.python.org/3/library/stdtypes.html#str.encode): string-to-bytes conversion rules and error handling.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()`, and `check_needs_rehash()`.
