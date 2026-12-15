# Canonical Equivalence in Unicode and Its Impact on Password Hashing

> **Chapter:** Unicode and Normalization
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from standard encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, work-factor tuning, hash upgrades, and protecting the login flow.
>
> **Objective:** Understand **canonical equivalence** in Unicode and distinguish *precomposed* vs. *decomposed* representations from actual UTF-8 byte sequences; know when NFC/NFD gives equivalent strings identical password hashing inputs, why stored password processing rules must never be altered arbitrarily, and how to implement and test a consistent Unicode policy across registration, login, change, and password reset.

## 1. What Is Canonical Equivalence?

In Unicode, a character a reader sees on screen does not necessarily have only **one representation as a sequence of Unicode codes** (*code points*). Some text has multiple representations that the Unicode standard defines as **canonically equivalent**.

For example, the letter **é** can be represented by:

- **Precomposed form:** a single code point **U+00E9**, LATIN SMALL LETTER E WITH ACUTE.
- **Decomposed form:** two consecutive code points **U+0065** (letter e) and **U+0301** (COMBINING ACUTE ACCENT).

Both forms look like the same letter **é** in many fonts and belong to the same **canonical equivalence** class, yet when UTF-8 encoded they become **different byte sequences**.

~~~text
Precomposed:       U+00E9                  -> UTF-8: C3 A9
Decomposed:        U+0065 U+0301           -> UTF-8: 65 CC 81

Typical rendering: é                         é
Code points:       [U+00E9]                [U+0065, U+0301]
UTF-8 bytes:       2                         3
~~~

In **password hashing**, this matters greatly: Argon2id, bcrypt, scrypt, and PBKDF2 fundamentally take **an input byte sequence**. Without a Unicode normalization policy, two visually identical strings can yield different password hashes — and a password typed on another device may be rejected.

**Canonical equivalence does not mean all visually similar strings are equivalent.** It is a relationship defined by Unicode normalization data, not by fonts, visual perception, or language intuition.

## 2. Distinguishing Displayed Characters, Code Points, and Bytes

Three layers frequently conflated:

| Concept | Meaning | Example with é |
| --- | --- | --- |
| **Grapheme cluster** | Unit of text a user typically views as one displayed character. | Both forms are usually **one** displayed character cluster. |
| **Unicode code point** | Value `U+....` representing a Unicode element. | Precomposed has **1** code point; decomposed has **2**. |
| **UTF-8 byte** | Concrete data passed to the cryptographic library after encoding. | **C3 A9** or **65 CC 81**. |

An application's length-checking function might use **bytes, code points, or grapheme clusters**, producing different measurements. In Python, `len()` on a string counts code points (more precisely: string elements corresponding to code points); `len()` on `bytes` counts bytes. In JavaScript, `string.length` counts **UTF-16 code units**, creating further differences for characters outside the BMP.

### Verifying with Python

~~~python
import unicodedata

precomposed = "\u00e9"  # U+00E9: é
decomposed = "e\u0301"  # U+0065 U+0301: e + combining acute accent

assert precomposed != decomposed  # Compare unnormalized code points.
assert len(precomposed) == 1
assert len(decomposed) == 2

print(precomposed.encode("utf-8").hex())  # c3a9
print(decomposed.encode("utf-8").hex())   # 65cc81

print(unicodedata.normalize("NFC", precomposed))
print(unicodedata.normalize("NFC", decomposed))
assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)
~~~

**Note:** The first assertion above states that **the two code point sequences differ**, not that they are linguistically different letters. After applying the same normalization form, the application can bring them to the same representation.

### Vietnamese Example

For the letter **ấ**, it can be represented via a precomposed character or via the letter `a` and combining marks:

~~~text
U+1EA5                      LATIN SMALL LETTER A WITH CIRCUMFLEX AND ACUTE
U+0061 U+0302 U+0301        a + COMBINING CIRCUMFLEX + COMBINING ACUTE

Typical rendering: ấ
~~~

Decomposed forms do not necessarily preserve the same code point order or count after normalization; Unicode defines decomposition rules, **reorders combining marks by canonical combining class**, and recomposes where appropriate. Therefore, **never hand-write a manual replacement table** just for a few accented Vietnamese letters. Use the standard Unicode library's `normalize` function.

## 3. How Do NFC and NFD Preserve Canonical Equivalence?

Unicode Standard Annex #15 defines the common normalization forms:

| Form | Name | Processing | Effect on Equivalent Strings |
| --- | --- | --- | --- |
| **NFD** | Normalization Form D | Canonical decomposition and combining-mark ordering. | Two canonically equivalent strings become the same decomposed form. |
| **NFC** | Normalization Form C | Canonical decomposition, ordering, and canonical composition. | Two canonically equivalent strings become the same composed normalized form. |
| **NFKD** | Normalization Form KD | **Compatibility decomposition** and canonical ordering. | Can also merge strings that are *not* canonically equivalent. |
| **NFKC** | Normalization Form KC | Compatibility decomposition followed by composition. | Can also merge compatibility-equivalent representations. |

**NFC/NFD** rely on *canonical equivalence*; **NFKC/NFKD** also apply *compatibility equivalence*, which can make many strings with representational differences become identical.

~~~python
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert unicodedata.normalize("NFC", a) == "\u00e9"
assert unicodedata.normalize("NFC", b) == "\u00e9"

assert unicodedata.normalize("NFD", a) == "e\u0301"
assert unicodedata.normalize("NFD", b) == "e\u0301"

assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
assert unicodedata.normalize("NFD", a) == \
       unicodedata.normalize("NFD", b)
~~~

### Why Not Arbitrarily Replace NFC with NFKC?

For example, the character **ﬁ** (U+FB01, LATIN SMALL LIGATURE FI) and the two-character string **fi**:

~~~python
import unicodedata

ligature = "\uFB01"  # ﬁ
ordinary = "fi"

assert unicodedata.normalize("NFC", ligature) != \
       unicodedata.normalize("NFC", ordinary)

assert unicodedata.normalize("NFKC", ligature) == \
       unicodedata.normalize("NFKC", ordinary)
~~~

NFKC can fit within **an explicitly chosen and specified password normalization profile**, but that **does not mean** any application should arbitrarily switch NFC to NFKC. Choosing a normalization form is a **decision about password semantics**: changing it can break existing passwords or cause two previously distinct passwords to be accepted interchangeably.

In addition, **case folding**, trimming, lowercasing, removing whitespace, keyboard translation, and replacing lookalike characters are **not default parts of NFC/NFD**. Do not bundle them with normalization as if they were harmless preprocessing.

## 4. Two Equivalent Strings Hash Differently Without Normalization

A password hashing algorithm processes **bytes**, not how letters render on screen. If two canonically equivalent strings are encoded differently, the KDF inputs differ.

~~~text
Password A: "\u00e9"      -> UTF-8 C3 A9
Password B: "e\u0301"     -> UTF-8 65 CC 81

If NOT normalized:
    KDF(A, salt, parameters) uses bytes C3 A9
    KDF(B, salt, parameters) uses bytes 65 CC 81
    => a normal verifier will not treat them as the same password.

If both are normalized with NFC:
    NFC(A) -> UTF-8 C3 A9
    NFC(B) -> UTF-8 C3 A9
    => KDF input bytes are identical.
~~~

Example using SHA-256 **solely to inspect byte differences**, not as guidance to store passwords with SHA-256:

~~~python
import hashlib
import unicodedata

a = "\u00e9"
b = "e\u0301"

assert a.encode("utf-8") != b.encode("utf-8")
assert hashlib.sha256(a.encode("utf-8")).digest() != \
       hashlib.sha256(b.encode("utf-8")).digest()

nfc_a = unicodedata.normalize("NFC", a).encode("utf-8")
nfc_b = unicodedata.normalize("NFC", b).encode("utf-8")
assert nfc_a == nfc_b
~~~

**Do not call this a hash "collision."** When two strings yield the same byte sequence **after normalization**, producing the same output under the same salt/cost is **by design**, not a cryptographic collision. Conversely, **two strings with different bytes can look very similar** yet a password verifier treats them as distinct unless the application defines a shared handling rule.

**With randomly salted Argon2id**, two calls to `hash()` on the same NFC-normalized password still return **two different PHC strings** due to different salts. To verify a password, you must call `verify(stored_hash, candidate)` on bytes normalized according to the rule, **not** generate a new hash and compare strings with `stored_hash`.

## 5. Choosing a Unicode Handling Policy for Passwords

There are two clear design approaches:

- **Preserve exact input (raw UTF-8):** only the exact same code point sequence counts as the same password; canonical equivalence is **not handled** in the application. Advantage: the secret is untouched; drawback: users can be rejected after entering an equivalent representation on another device.
- **Apply a defined Unicode normalization profile:** e.g., **NFC then UTF-8** at **every password creation and verification point**. Advantage: canonically equivalent representations are treated as the same password; drawback: alters the input space and requires rule versioning.

Some standards or protocol profiles use **NFC**, whereas other authentication guidelines may recommend compatibility forms such as **NFKC/NFKD** depending on context and applicable specification version. Hence **there is no rule that "every application must always use NFC"** without consulting applicable standards. This lesson uses **NFC** to illustrate canonical equivalence and emphasize **consistency**; real implementations must decide the profile according to protocol, UX, libraries, and compliance obligations.

A policy can be stated explicitly:

~~~text
password_input_profile = "utf8_nfc_v1"
input_encoding          = "UTF-8 strict"
normalization_form      = "NFC"
case_conversion         = "none"
whitespace_trimming     = "none"
compatibility_folding   = "none"
create_hash_algorithm   = "argon2id"
create_hash_salt        = "random per hash"
~~~

**Scope limit:** NFC addresses canonical equivalence only. It **does not** detect breached passwords, gauge strength, prevent password reuse, verify identity, replace MFA, or protect against stolen sessions.

### What Happens Without an Explicit Policy?

Typical incident:

1. Registration uses the raw string and converts to UTF-8 before Argon2id.
2. The login form on another device automatically normalizes to NFC before sending.
3. Even though the user sees the same letters, the byte sequence entering the verifier differs from the original.
4. Valid passwords are rejected; users think their account is locked or compromised.

If both frontend and backend have their own logic, **the backend must decide the verification rule**; clients must not declare an arbitrary profile to force the backend down a weaker path. Avoid undocumented normalization inside a web component or framework while assuming the system is safe.

## 6. Order of Normalization, Validation, Hashing, and Storage

An NFC design for password hashing should clearly define the flows for **registration/password change** and **login**.

~~~mermaid
flowchart TD
    A["User enters Unicode password over TLS"] --> B["Cap request/raw input size"]
    B --> C["Decode valid Unicode, reject malformed input"]
    C --> D["Apply defined profile: NFC"]
    D --> E["Consistently UTF-8 encode"]
    E --> F{"What is the context?"}
    F -- "Create/change/reset password" --> G["Check password policy on prepared value"]
    G --> H["Argon2id hash, new random salt and current cost"]
    H --> I["Store PHC + password_input_profile in DB"]
    F -- "Login" --> J["Fetch stored scheme + input_profile"]
    J --> K["Prepare input per the record's exact profile"]
    K --> L["Verify using stored KDF + salt/cost"]
    L --> M{"Match?"}
    M -- "No" --> N["Generic error, rate limit"]
    M -- "Yes" --> O["MFA, session policy, optional safe rehash/migrate"]
~~~

**Diagram note:** With multiple legacy profiles, the login branch must **look up stored metadata before preparing input per profile**. If an application has supported NFC exclusively from day one, preparing NFC then verifying is sufficient. When legacy raw UTF-8 exists, do not normalize eagerly across all records and break compatibility.

**Recommended execution order:**

1. Cap **request and raw input size** before running normalization to avoid processing abnormally huge strings.
2. Validate Unicode input; for JSON APIs, enforce consistent decoding and reject malformed strings (such as unpaired surrogates depending on language/runtime).
3. Apply a **versioned profile** on the server; do not let the client decide.
4. Encode UTF-8 per the defined rule.
5. When **creating a new password**, check policy on the appropriate value (length, breached passwords, post-normalization cap), hash with Argon2id using a **fresh salt** and benchmarked work factor.
6. When **logging in**, prepare the candidate password per the credential's profile and call the **verify API** using the salt/cost in the stored hash. **Do not** enforce stricter new-password rules before verifying legacy credentials if doing so would lock users out erroneously.
7. After successful verification, enforce MFA, rate limiting, and account policies; only when permitted, upgrade hash/profile via a safe update.

## 7. Python Example: NFC, UTF-8, and Argon2id

This section uses Python's standard library **unicodedata** and **argon2-cffi** for practice. Python requires installing the Argon2id library:

~~~bash
pip install argon2-cffi
~~~

The goal is to **explicitly prepare the UTF-8 byte sequence** before calling the hash/verify API, making the application's Unicode policy explicit. The example uses an operational cap of **4,096 bytes** for raw and post-NFC input; this is an anti-abuse illustration, **not a standardized password limit for all applications**.

~~~python
import unicodedata

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

MAX_PASSWORD_INPUT_BYTES = 4096

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; requires benchmarking.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


class PasswordInputError(ValueError):
    """Input does not satisfy format/limit requirements."""


def prepare_password_utf8_nfc(value: str) -> bytes:
    if not isinstance(value, str):
        raise PasswordInputError("Expected a Unicode string")

    try:
        raw_bytes = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise PasswordInputError("Invalid Unicode input") from exc

    # Cap before normalizing to reduce oversized-processing risk.
    if len(raw_bytes) > MAX_PASSWORD_INPUT_BYTES:
        raise PasswordInputError("Password input too long")

    normalized = unicodedata.normalize("NFC", value)
    encoded = normalized.encode("utf-8", errors="strict")

    # Enforce limit on data ACTUALLY passed to the KDF.
    if len(encoded) > MAX_PASSWORD_INPUT_BYTES:
        raise PasswordInputError("Prepared password too long")

    return encoded


def create_password_hash(new_password: str) -> str:
    prepared = prepare_password_utf8_nfc(new_password)

    # Illustrative guard; real policy must check length,
    # password breach screening, and input policy.
    if len(prepared) == 0:
        raise PasswordInputError("Password cannot be empty")

    # argon2-cffi API accepts bytes and generates a fresh salt.
    return hasher.hash(prepared)


def verify_password_nfc(stored_phc_hash: str, supplied: str) -> bool:
    prepared = prepare_password_utf8_nfc(supplied)
    try:
        return hasher.verify(stored_phc_hash, prepared)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Real systems report record errors via operational channels,
        # without exposing hash contents or input.
        raise RuntimeError("Stored hash cannot be verified") from exc
~~~

**Explanation:**

- **`unicodedata.normalize("NFC", value)`** brings canonically equivalent strings to the same normalized Unicode string.
- **`encode("utf-8", "strict")`** enforces a single byte rule while rejecting unencodable Unicode rather than substituting another character.
- **`hasher.hash(prepared)`** generates a fresh random salt and stores salt, m/t/p, version, and digest in the PHC string.
- **`hasher.verify(stored_hash, prepared)`** uses the salt and cost stored in the hash; it never generates a new hash to compare strings.
- The input-preparation function **does not lowercase, trim, or apply NFKC**. Any additional transformation must be part of an explicitly defined and tested profile.
- **Never send passwords or prepared bytes to logs**. Log only appropriate non-sensitive status/error categories.

If the system uses a pepper, the input profile must define the **processing order** among NFC, encoding, HMAC with the pepper, and Argon2id. Do not change the order or drop the pepper; doing so can make all existing hashes fail verification. Secret peppers must stay outside the database.

### Testing Equivalence on the Same Password

~~~python
password_a = "Ca ph\u00e9 m\u1edbi 2026!"
password_b = "Ca phe\u0301 m\u1edbi 2026!"

# The two code point strings differ, yet are equivalent under NFC.
assert password_a != password_b
assert prepare_password_utf8_nfc(password_a) == \
       prepare_password_utf8_nfc(password_b)

stored_hash = create_password_hash(password_a)
assert verify_password_nfc(stored_hash, password_a)
assert verify_password_nfc(stored_hash, password_b)

other_hash = create_password_hash(password_b)
assert other_hash != stored_hash  # Fresh random salt.
assert verify_password_nfc(other_hash, password_a)
~~~

In this example, the letter **é** in *phé* is encoded two ways; the rest of the password is identical. This is test data only and should not be used as a real password.

### Also Test Decomposed Vietnamese Diacritics

~~~python
composed = "\u1ea5"       # ấ
decomposed = "a\u0302\u0301"  # a + circumflex + acute

assert composed != decomposed
assert prepare_password_utf8_nfc(composed) == \
       prepare_password_utf8_nfc(decomposed)
~~~

For interfaces frequently used with Vietnamese keyboards, test multiple combining marks, multi-code-point characters, copy/paste from other documents, and different devices/OSes; do not test ASCII alone.

## 8. Canonical Equivalence Is Not "Looking Alike"

Unicode contains *confusable* pairs — characters that look nearly identical yet are **not canonically equivalent**. For example, Latin **a** (U+0061) and Cyrillic **а** (U+0430) can look very similar in some fonts, yet NFC does not turn them into the same character.

~~~python
import unicodedata

latin_a = "a"         # U+0061 LATIN SMALL LETTER A
cyrillic_a = "\u0430" # U+0430 CYRILLIC SMALL LETTER A

assert unicodedata.normalize("NFC", latin_a) != \
       unicodedata.normalize("NFC", cyrillic_a)
~~~

Other strings also do not become identical under NFC alone:

| Two Strings | How Can They Differ? | Does NFC Auto-Merge? |
| --- | --- | --- |
| **Password** and **password** | Differ in upper/lower case. | **No**; NFC does not casefold. |
| **páss** and **pass** | Differ in diacritics. | **No**; NFC does not strip diacritics. |
| **mật khẩu** and **mật khẩu** with leading/trailing spaces | Differ in whitespace code points. | **No**; NFC does not trim. |
| Latin **a** and Cyrillic **а** | Different scripts though visually similar. | **No**. |
| **ﬁ** ligature and **fi** | Compatibility equivalence, not canonical equivalence. | **No** under NFC; NFKC can merge. |
| Emoji variants with variation selector/ZWJ | Different code point sequences changing rendering. | **Not merged by default**. |

**Common mistake:** login systems "fixing" Unicode strings via lowercasing, accent stripping, or deleting control characters to make matching easier. That can collapse two distinct secrets into one and make user behavior unpredictable. If certain characters must be restricted due to processing or UI risks, place that in an **explicitly explained registration policy**, without silently altering the user's password.

Canonical equivalence addresses **canonical representation**, not anti-spoofing for characters in usernames, URLs, emails, IDNs, or admin UIs. **Account identifier normalization** is a separate problem, and email/username rules should not be applied to passwords.

## 9. Versioning Profiles: Protecting Legacy Passwords

This is the area most prone to operational bugs. Suppose an application used **raw UTF-8** when users set passwords, and the team later switched to NFC without storing metadata.

~~~text
Old account:
    input_profile = raw_utf8_v0
    stored_hash = Argon2id(raw_utf8(password_at_registration), salt_old, cost_old)

New code:
    default input_profile = utf8_nfc_v1
    verify(Argon2id, NFC(password_input))

Consequence:
    If password_at_registration was entered in decomposed form,
    the new code NFC-normalizes => candidate bytes change.
    Previously valid passwords can be rejected.
~~~

**Do not do that.** You cannot extract original passwords from old digests to "normalize the whole DB" with a single SQL migration.

### Store Explicit Metadata

A record may contain:

~~~text
password_scheme            = argon2id
password_hash              = $argon2id$v=19$m=...,t=...,p=...$...$...
password_input_profile     = raw_utf8_v0 | utf8_nfc_v1
password_revision          = 18
password_changed_at        = ...
~~~

**`password_input_profile`** is not the Argon2 algorithm version. Two hashes both using Argon2id `v=19` can differ in **password input semantics**. Changing `m/t/p`, salt, or algorithm version does not replace recording the profile.

| Profile | On Verify | When Writing New Hash |
| --- | --- | --- |
| **raw_utf8_v0** | Keep code points exactly as entered; UTF-8 encode per confirmed legacy logic. | **Do not create new ones** for new signups/password changes once policy moved. |
| **utf8_nfc_v1** | NFC normalize, UTF-8 encode, then verify against encoded hash. | Use NFC and Argon2id with fresh salt/current cost. |
| **Unknown profile** | Do not try all forms until one matches; fail closed. | Require recovery / data assessment workflow. |

### Safe Transition Path

1. **Inventory real data:** inspect how past frontend/backend versions handled strings; identify encoding, normalization, trim/casefold, and other rules.
2. **Deploy read support first:** all login instances must understand both old and new profiles **before** writing any new-profile hashes.
3. **New registration, change, and password reset** use only the current profile; write scheme/hash/profile/version together.
4. **Legacy login:** select the old profile from the **server record**, verify with the exact old bytes/salt/cost. Once matched and policy allows, prompt the user to set a new password under the current profile or execute a designed/verified migration.
5. **Do not blindly try multiple profiles:** falling back from raw to NFC to NFKC can accept strings never chosen as the password, expanding the valid set uncontrollably and hurting auditability.
6. **CAS when writing upgrades:** match `password_revision` or old encoded hash to avoid overwriting a concurrent change/reset.
7. **Inactive accounts** cannot be upgraded automatically without the original password; use a secure reset flow when retiring legacy support.
8. **Rollback** must still read newly created profiles/hashes; do not roll back to raw-UTF-8-only code and lock out newly created accounts.

**Can we rehash on successful login?** Yes, though changing profiles can alter the accepted string set even when the user's real password did not change. Using the exact **candidate password just verified under the old profile**, the app can prepare NFC and save a new hash under a tested migration decision with proper notification/UX. For conservative systems, **prompting the user to explicitly set a new password** is even easier to explain. Never rehash the **old hash string** as if it were the original password.

## 10. Transactions, Concurrency, and Profile Constraints

Suppose login session A has just verified a legacy hash and is preparing to migrate its profile to NFC, while the user on device B is changing their password. If A updates the hash by `user_id` **without checking revision**, B's new hash could be overwritten.

A conditional update:

~~~sql
UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_phc,
    input_profile = 'utf8_nfc_v1',
    password_revision = password_revision + 1,
    updated_at = now()
WHERE user_id = :user_id
  AND encoded_hash = :old_phc
  AND input_profile = :old_input_profile
  AND password_revision = :old_password_revision;
~~~

If the affected row count is **0**, reload state and handle per policy; **never** retry an unconditional `UPDATE`. If the program also needs to update a session epoch, reset-token revocation, or outbox notification, group related updates in **one short transaction** and commit only when all invariants hold.

Argon2id password hashing is CPU/RAM-intensive and should be computed **outside lock-holding transactions**, after preparing input under the right profile. Re-check credential state at commit time because the record may have changed while the KDF ran.

## 11. Length, Input Handling, and Resource Limits

Canonical equivalence also affects **how password length is checked**. An accented letter may be represented by multiple code points/bytes before normalization. If policy counts code points before NFC while the database/KDF uses post-NFC bytes, users may get inconsistent results.

### Choose and Document the Measurement Unit

| Measurement | Example with é | Key Consideration |
| --- | --- | --- |
| Grapheme cluster | Typically 1 displayed unit. | Matches user-perceived length, but Unicode segmentation is complex. |
| Python `len()` on string | 1 for precomposed, 2 for decomposed. | Counts code points; does not reflect canonical equivalence automatically. |
| UTF-8 byte length | 2 bytes or 3 bytes before NFC. | Relevant to input data caps, libraries, and network limits. |
| Post-NFC + UTF-8 | Same 2 bytes in this example. | Canonically equivalent strings are handled consistently. |

**Best practices:**

- Set a **raw request size limit** to prevent transmitting and parsing huge inputs.
- Normalize according to the accepted profile.
- Check the final byte limit **on the prepared data** before the KDF.
- If policy requires a minimum length in "characters," specify whether that means code points or grapheme clusters, and apply the **exact same rule** across registration/password change/reset.
- Never slice by byte count in a way that corrupts UTF-8, and never silently trim leading/trailing spaces.
- Test very long combining-mark sequences, invalid characters, and cross-device Unicode differences; cap resources rather than assuming normalization is always cheap on arbitrary input.

Example:

~~~python
import unicodedata

raw = "e\u0301"
nfc = unicodedata.normalize("NFC", raw)

assert len(raw) == 2
assert len(raw.encode("utf-8")) == 3

assert len(nfc) == 1
assert len(nfc.encode("utf-8")) == 2
~~~

**Bcrypt requires special attention to input limits** in many implementations, typically **72 bytes**. Multi-byte Unicode characters can hit that threshold sooner than users expect. Never truncate Unicode passwords to "fit 72 bytes," as that can turn multiple distinct passwords into the same input. If bcrypt is required for legacy or compliance reasons, know the library's exact limits and preprocessing rules, and maintain a safe upgrade path.

## 12. Hazards Not to Confuse with Canonical Equivalence

| Misconception | Why It Is False | Correct Handling |
| --- | --- | --- |
| "Two strings that look alike must verify identically." | Fonts can display confusables, which Unicode canonical equivalence does not cover. | Normalize only per the defined profile; never alter lookalikes arbitrarily. |
| "NFC means lowercasing and stripping accents." | NFC preserves case distinctions and meaningful diacritics. | Do not auto-casefold/strip diacritics. |
| "NFKC is identical to NFC; switching has no effect." | NFKC also does compatibility folding such as ligature `ﬁ`. | Pick a specific profile; version changes. |
| "Just normalizing at login is enough." | Hashes created from legacy raw inputs can stop verifying. | Maintain compatibility per stored profile; controlled migration. |
| "Just update the version field in the DB." | Metadata cannot turn an old hash into a hash of normalized input. | Verify against the old version, then rehash verified input or require reset. |
| "Argon2id already has a salt so Unicode does not matter." | Salts defeat precomputation, not differing input bytes. | Define an input profile before the KDF. |
| "Two PHC hashes of the same NFC password must be identical." | Random salts make encoded hashes differ. | Call `verify()` against the stored hash. |
| "Normalization gives passwords higher entropy." | It can **merge** multiple representations into one class and adds no unpredictability. | Still need strong passphrases and high KDF cost. |
| "Changing the Unicode profile is a hash algorithm upgrade." | Profiles specify byte inputs; Argon2id v/m/t/p specify the algorithm. | Manage profile separately from scheme/params. |
| "We can log Unicode passwords to debug." | Passwords can leak via logs/telemetry. | Use synthetic test vectors and secret-free metrics. |
| "Rate limiting stops offline guessing." | An adversary with the DB can guess off-server. | Use salts, Argon2id/scrypt or suitable KDF, and protect the DB. |
| "Same normalization rules for email/username and password." | Identifiers and passwords have different semantic policies. | Design and test each profile separately. |

### Avoid the Term "Unicode Hash Collision"

When two equivalent representations become the **same byte string** via NFC, producing the same hash under the same salt is not a collision. A **cryptographic hash collision** occurs when two **different** inputs yield the same hash output under a specific definition; canonical equivalence here is **transforming the input before hashing**.

When assessing security strength, note that normalization can reduce the number of distinct byte sequences treated as separate passwords. It can improve **consistency of UX** without making passwords stronger against offline guessing. Never treat NFC as a substitute for breached-password checks, Argon2id, or MFA.

## 13. Test Matrix and Implementation Checklist

### Required Test Vectors

| Case | Result Under Illustrative NFC Profile |
| --- | --- |
| U+00E9 and U+0065 U+0301 | Same UTF-8 bytes after NFC; verify as same password. |
| U+1EA5 and U+0061 U+0302 U+0301 | Same string after NFC; can verify against same hash. |
| Different uppercase/lowercase | **Not automatically treated as the same password.** |
| With and without leading/trailing whitespace | **Different**, not auto-trimmed. |
| Latin `a` and Cyrillic `а` | **Different**; NFC does not resolve confusables. |
| Ligature `ﬁ` and letters `fi` | **Different under NFC**, can be merged under NFKC. |
| Emoji with and without variation selector/ZWJ | Not auto-merged unless canonically equivalent. |
| Two hashes of the same post-NFC password | PHC strings usually **differ due to salt**, yet same password verifies true. |
| Legacy raw UTF-8 password | Verify using **raw profile**; do not force NFC and falsely reject. |
| Record with unsupported profile | **Fail closed**, provide safe recovery. |
| String with unpaired surrogate / invalid UTF-8 | Reject in a controlled way, never silently replace. |
| Very long string or abnormal combining marks | Checked by pre- and post-normalization limits, no resource exhaustion. |
| Password change or reset under new profile | Hash new password directly, fresh salt, store correct input profile. |
| Login concurrent with reset/profile migration | CAS prevents overwriting newly changed hash. |
| Same password across different devices/keyboards | Canonically equivalent forms accepted consistently per profile. |

### Representative Python Tests

~~~python
import unicodedata

cases_equal_after_nfc = [
    ("\u00e9", "e\u0301"),
    ("\u1ea5", "a\u0302\u0301"),
]

for left, right in cases_equal_after_nfc:
    assert left != right
    assert unicodedata.normalize("NFC", left) == \
           unicodedata.normalize("NFC", right)

cases_not_equal_under_nfc = [
    ("Password", "password"),
    ("password ", "password"),
    ("\uFB01", "fi"),
    ("a", "\u0430"),
]

for left, right in cases_not_equal_under_nfc:
    assert unicodedata.normalize("NFC", left) != \
           unicodedata.normalize("NFC", right)
~~~

**This is a functional test suite for normalization**, not proof of password hash strength or overall system security. In production testing, include actual hash records generated under legacy profiles, test against the real libraries/OSes/frameworks in use, and validate the full flow from request to database.

### Checklist

1. **Define accurately** the password input profile: NFC, NFD, NFKC/NFKD, or raw UTF-8, along with encoding and version.
2. **Apply consistently on the backend** for registration, change/reset, and verify; never let the frontend decide the normalization form.
3. Distinguish **canonical equivalence** from compatibility mapping, case folding, diacritic stripping, whitespace handling, and confusables.
4. Use a **standard Unicode library**, not hand-written Vietnamese accent composition/decomposition tables.
5. Check the **raw input limit** before normalization and the **prepared byte limit** after normalization; never truncate.
6. New password hashes use **Argon2id or a suitable dedicated KDF**, fresh salt every time, and benchmarked cost parameters.
7. Verify via the KDF's API on the **byte sequence prepared under the stored hash's exact profile**.
8. **Version profiles** when legacy hashes exist; never change the semantics of all credentials in a single deploy.
9. Maintain a tested migration/rehash or reset plan using **CAS/transactions** so concurrent password changes are not overwritten.
10. Maintain rate limiting, MFA, session protection, anti-account-enumeration, and token revocation on password change/reset.
11. Never log **passwords, normalized password bytes, peppers, or encoded hashes** in unnecessary logs/telemetry.
12. Test with **precomposed/decomposed Vietnamese vectors**, confusables, and emojis across multiple devices/languages; monitor login errors after rollout.
13. Align Unicode handling across services; never let one service normalize while another skips it.
14. Cross-check applicable standards and Unicode/KDF library documentation before selecting or changing a profile.

**Remember:** **Canonical equivalence** lets two Unicode strings with different code points yet equivalent standard meaning be converted to **one common form** via NFC or NFD. For password hashing, this is an **input-byte preparation rule before the KDF** — not an automatic property of Argon2id and not a way to make passwords stronger. Choose a clear profile, apply it uniformly, version it when legacy records exist, and continue using **fresh salts + strong work factors + proper verification** to protect passwords and the login experience.

**References:** [Unicode Standard Annex #15 — Unicode Normalization Forms](https://unicode.org/reports/tr15/), [Unicode Standard Annex #29 — Unicode Text Segmentation](https://unicode.org/reports/tr29/), [RFC 8265 — Preparation, Enforcement, and Comparison of Internationalized Strings Representing Usernames and Passwords](https://www.rfc-editor.org/rfc/rfc8265), [Python unicodedata](https://docs.python.org/3/library/unicodedata.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). When implementing, confirm the profile matches the protocol, library versions, and current security policy.
