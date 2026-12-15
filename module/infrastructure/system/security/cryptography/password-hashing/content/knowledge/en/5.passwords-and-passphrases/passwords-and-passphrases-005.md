# Allowing Unicode characters in passwords and passphrases

Users may want to set passwords using Vietnamese diacritics, Arabic, Chinese, characters from other scripts, spaces, or emoji. **Authentication systems should accept Unicode**, because restricting passwords to ASCII narrows user choices, creates friction for multilingual users, and encourages short, predictable patterns.

However, supporting Unicode is not as simple as removing a `[A-Za-z0-9]` validation regex. The same character displayed on screen can be represented by different Unicode code sequences; length limits counted in "characters" may differ from byte limits; and different hashing libraries or storage layers handle strings differently. If **registration**, **password change**, and **login** flows do not process input consistently, users may enter what looks like the "exact password" and still get rejected.

This lesson places Unicode within the core goal of the password hashing module: enabling convenient passwords or passphrases, verifying reliably, defending against **offline guessing when hashes leak**, and preserving the ability to upgrade hashing algorithms and parameters.

## 1. What is Unicode in a password?

**Unicode** is a standard assigning code points to characters and symbols across many languages. **UTF-8** is an encoding of those code points into bytes. Web applications typically receive text as strings and convert them to UTF-8 bytes before passing them to cryptographic functions.

Three ways of "counting length" must be distinguished:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Byte** | Actual data unit of UTF-8 | `A` uses 1 byte; precomposed `é` uses 2 bytes |
| **Code point** | A single Unicode code value | Precomposed `é` is 1 code point; `e` + combining acute accent is 2 code points |
| **Grapheme cluster** | A character unit perceived by a user when reading or editing text | An emoji with a skin-tone modifier, or a family emoji joined by special characters, can consist of multiple code points |

In Python, `len(text)` counts code points of a normal string; `len(text.encode("utf-8"))` counts bytes. The two counts often differ with Vietnamese diacritics or emoji. Counting grapheme clusters requires specialized Unicode segmentation algorithms and depends on the Unicode version; do not infer it from `len()` alone.

### Same appearance, different code sequences

For instance, the letter **é** can be represented by:

- One precomposed code point: `U+00E9` (LATIN SMALL LETTER E WITH ACUTE).
- Two code points: `U+0065` (letter `e`) and `U+0301` (COMBINING ACUTE ACCENT).

Both strings may look identical when rendered, yet their underlying UTF-8 byte sequences differ. If an application hashes raw input bytes directly without a normalization policy, users typing from different keyboards or devices may get different verification results.

```text
Precomposed representation: é      U+00E9          UTF-8: C3 A9
Decomposed representation:  e◌́     U+0065 U+0301   UTF-8: 65 CC 81
Display usually looks identical, yet underlying bytes differ.
```

This occurs especially frequently in languages with diacritics, including Vietnamese. It is a **compatibility and representation-consistency** issue, not evidence that Unicode is weaker than ASCII.

## 2. Input policy: support Unicode without arbitrarily mutating passwords

A sound password policy should support valid Unicode strings in a predefined, stable manner applied uniformly everywhere verification happens.

### What should be allowed

- Accented letters and non-ASCII scripts.
- Spaces inside passphrases, including leading or trailing spaces if policy permits; users must be informed clearly how the system handles them.
- Symbols and emoji if the entire input, transmission, storage, and verification pipeline supports them.
- Pasting from password managers; do not block paste or alter characters on paste.
- Passwords long enough for passphrases or randomly generated strings, instead of arbitrary 16–20 character caps.

### Operations prone to causing bugs

**Do not automatically** perform the following operations on passwords unless they are an explicitly designed and documented part of the policy:

| Operation | Why it causes bugs |
| --- | --- |
| `trim()` or `strip()` | Drops leading or trailing spaces, changing the secret the user entered |
| Lowercasing everything or `casefold()` | Causes two distinct passwords to become equivalent and reduces the distinguishable secret space |
| Stripping Vietnamese diacritics, combining marks, or emoji | Alters the password and can break verification across devices |
| Converting "look-alike" characters to ASCII | Conflates distinct code points, such as Latin `a` and Cyrillic `а` |
| Collapsing consecutive spaces into one space | Mutates a passphrase the user intentionally entered |
| Truncating after a byte count without error | Two passwords sharing the same prefix may verify identically |

Practical rule: **a password is a secret requiring exact verification**, not a username or search query to sanitize for fuzzy matching. If normalization exists, treat it as an explicit part of the password verification protocol and apply it at both hashing and checking.

## 3. Unicode normalization: how do NFC and NFKC differ?

**Unicode normalization** maps equivalent representations into a canonical form. Two common forms are:

| Form | Purpose | Important characteristics for passwords |
| --- | --- | --- |
| **NFC** (Normalization Form C) | Composes canonically equivalent sequences into a standard form | Makes precomposed `é` and `e` + combining acute accent become the same canonical string |
| **NFKC** (Normalization Form KC) | Further normalizes compatibility equivalents | Can equate characters or presentation forms that users regard as distinct; scope requires careful review |

Illustrative Python example:

```python
import unicodedata

precomposed = "café"
decomposed = "cafe" + chr(0x0301)  # e + combining acute accent

assert precomposed != decomposed
assert unicodedata.normalize("NFC", precomposed) == unicodedata.normalize(
    "NFC", decomposed
)
```

If **NFC** is chosen as policy, every password creation and verification point must invoke the same normalization before UTF-8 encoding and hashing. With NFKC, equivalence is broader; evaluate user expectations and the risk of multiple distinct inputs collapsing into one verified value. Do not pick a form simply because it makes "everything that looks alike" identical: **Unicode normalization is not a confusable-character detector**.

In the implementation example below, the application policy is **NFC, no case folding, no space trimming, no diacritic stripping**. This is an illustrative engineering choice; real applications must align policy with product requirements, libraries, and legacy account migration mechanisms.

### Why never change policies silently?

Suppose an application previously hashed raw UTF-8 bytes, and today adds NFC. A password registered using a decomposed sequence may have produced a hash from different bytes than the NFC string. If the app simply switches verification to NFC, some existing users will **be unable to log in**.

Likewise, switching from NFC to NFKC alters the set of passwords treated as equivalent. The normalization policy must be treated as **a version of the verification protocol**, requiring a hash migration or password reset plan rather than a silent change.

## 4. Length limits: visible characters do not equal byte counts

Many bugs happen when the frontend counts characters while the backend or hashing library limits bytes. For example, an ASCII character normally takes 1 UTF-8 byte, whereas an accented letter or emoji can take multiple bytes. A 40-character Unicode passphrase can easily exceed 40 bytes.

Thus distinguish clearly:

1. **Minimum length** to encourage unpredictable passwords: define in a consistent unit (such as Unicode code points after normalization), paired with common/breached password checks. Never infer entropy from character count alone.
2. **Reasonable maximum limit** to prevent oversized payloads from exhausting resources: can be bounded in UTF-8 bytes after normalization and rejected explicitly when exceeded; never silently truncate.
3. **Hashing library limits**: verify documentation and actual behavior of the algorithm/library on long Unicode inputs.

**bcrypt** requires special care: many traditional implementations process at most **72 bytes** of password input. That is **bytes**, not 72 Unicode characters. Some older libraries silently drop excess bytes; other versions throw an error. Both cases must be handled transparently by design. If an application needs to support long Unicode passwords without hitting that limit, an appropriate **Argon2id** library is often a cleaner choice once costs are tuned and load-tested.

Never roll your own input truncation to fit bcrypt's limit. If legacy systems require keeping bcrypt, follow a validated input policy and preprocessing scheme; any compatibility change needs versioning and a migration plan. **Do not assume taking SHA-256 of a password before passing it to bcrypt is a trivial fix**: such a change affects input representation and encoding, compatibility, and verification flows.

### Which "character" level should be shown to users?

UIs typically need simple messages like "password too short" or "too long." However:

- Code points are straightforward to implement and check uniformly across programming languages.
- Grapheme clusters align closely with how users count visible characters, yet grapheme segmentation is more complex and varies across library versions.
- Bytes are essential to prevent huge inputs and verify library limits.

If the frontend shows a counter, ensure it does not contradict backend rules. The backend must remain the final enforcement authority, while the UI helps users understand limits. Do not treat JavaScript `string.length` as if it always counts code points: it counts UTF-16 code units, which can differ for emoji outside the BMP.

## 5. Registration and login flows with Unicode passwords

In systems using password hashing, verification flows should apply identical preprocessing on both ends:

```mermaid
flowchart TD
    A[User enters Unicode password at registration] --> B[Validate valid Unicode string]
    B --> C[Normalize per chosen policy: NFC]
    C --> D[Check policy and byte limits]
    D --> E[Encode UTF-8 and hash with Argon2id + unique salt]
    E --> F[(Store hash record and policy version)]
    G[User enters password at login] --> H[Validate and NFC-normalize per exact version]
    H --> I[Check limits and call library verify]
    F --> I
    I --> J{Match?}
    J -->|Yes| K[Establish session, evaluate hash upgrade]
    J -->|No| L[Safely reject login]
```

In practice, legacy accounts using another preprocessing version may require an additional branch. What matters is that **the password string passes through the exact same normalization and encoding prior to hashing/verifying according to that record's own policy**.

Essential precautions:

- Transmit passwords over **HTTPS/TLS**; never include them in URLs or logs.
- Use a reputable password hashing library; never hand-roll hash string comparisons.
- Each password receives a **unique random salt** generated by the library; salts may be stored alongside the hash.
- With Argon2id, tune memory, time, and parallelism to real resources; with scrypt, bcrypt, or PBKDF2, pick cost parameters suited to infrastructure.
- When updating parameters or algorithms, **rehash from the user's entered password only after verification succeeds**; upgrading a hash must never unintentionally alter an account's Unicode rule.
- Rate limiting, MFA, session management, and hash backup protection remain essential; Unicode does not replace these defenses.

## 6. Python example: NFC normalization before Argon2id

This example uses `argon2-cffi` alongside Python's standard `unicodedata` module. `PasswordHasher` accepts Python strings and performs UTF-8 encoding during hashing/verification. The app defines a single normalization point so registration and login never diverge.

```python
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Illustrative configuration: must be load-tested against real memory budgets.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
)

MAX_PASSWORD_UTF8_BYTES = 1024  # Application-level resource cap


def prepare_password(raw_password: str) -> str:
    if not isinstance(raw_password, str):
        raise TypeError("Password must be a string")

    normalized = unicodedata.normalize("NFC", raw_password)

    # encode also validates that the string contains valid Unicode scalars.
    password_bytes = normalized.encode("utf-8")
    if len(password_bytes) > MAX_PASSWORD_UTF8_BYTES:
        raise ValueError("Password is too long")

    # Never trim, casefold, or truncate characters or bytes.
    return normalized


def hash_for_registration(password: str) -> str:
    prepared = prepare_password(password)
    # Random salt and parameters are embedded in the library-generated hash string.
    return hasher.hash(prepared)


def verify_for_login(candidate: str, stored_hash: str) -> bool:
    try:
        prepared = prepare_password(candidate)
        return hasher.verify(stored_hash, prepared)
    except (
        UnicodeError,
        ValueError,
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        return False


composed = "café"
decomposed = "cafe" + chr(0x0301)
stored_hash = hash_for_registration(composed)

assert verify_for_login(decomposed, stored_hash)
assert not verify_for_login("cafe", stored_hash)
```

Meaning of the example:

- Precomposed `café` and `cafe` with a combining acute accent are mapped by NFC to the same form, so verification succeeds.
- Unaccented `cafe` remains a distinct password and is rejected.
- Validation rejects overly long inputs or invalid UTF-8 sequences cleanly; there is no silent truncation.
- The hash stored in the DB is the salted, costed Argon2id output; **normalized plaintext passwords are never stored**.
- `memory_cost=65536` represents ~64 MiB of memory per computation; this is not a one-size-fits-all recommendation. Measure concurrency to avoid RAM exhaustion.

This example omits full common-password checks, minimum-length rules, DB integration, account enumeration protection, and session management. In real apps, handle authentication failures with generic messages, log secret-scrubbed events, and store a **preprocessing policy version** when multiple account generations coexist. Never log `password`, `prepared`, or `password_bytes`.

## 7. Maintaining compatibility when changing Unicode policies

This issue is easily overlooked when a running system adds Unicode support or NFC normalization.

Suppose there are three account generations:

| Generation | Preprocessing before hashing | Risk when switching to NFC |
| --- | --- | --- |
| **Legacy-ASCII** | Accepted ASCII only, hashed raw bytes historically | Most ASCII passwords remain unchanged, though legacy hash formats still require verification |
| **Legacy-UTF8-raw** | Accepted Unicode and hashed unnormalized UTF-8 bytes | Same visible letters may have been stored as different bytes; abruptly changing verification can lock out accounts |
| **NFC-v1** | NFC-normalized, then UTF-8 encoded for hashing | Verifies reliably as long as all services share the same version and rules |

### Safe migration procedure

1. **Store/identify the processing version per record**, e.g., `password_input_policy = "utf8-raw-v1"` or `"nfc-v1"`, in addition to hash algorithm metadata. Never guess from whether a password looks Vietnamese.
2. **Verify under the record's original policy.** If a record originally hashed raw UTF-8, verify strictly under the legacy mechanism first; do not silently switch to NFC.
3. **After verification succeeds**, normalize the user-supplied password under the new policy, generate a new hash with a unique salt and suitable Argon2id settings.
4. **Conditionally update** the hash record and policy version in the same transaction, ensuring you do not overwrite a password changed concurrently elsewhere.
5. If safe verification is impossible due to malformed formats, missing metadata, or retired legacy libraries, provide a **controlled password reset flow**.

Do not implement "if NFC fails, try multiple conversions, diacritic removals, case changes, and whitespace trimming" to boost login success rates. That lets multiple distinct inputs unlock one account, reducing precision and complicating security audits.

**Upgrading hash parameters** and **changing normalization rules** are two independent changes. An account can use new Argon2id parameters with an old Unicode policy, or vice versa. Metadata must be rich enough for the system to know precisely how to verify.

### Cross-platform consistency

Web apps, mobile apps, auth services, and background jobs must follow the same policy. Avoid normalizing one way in the frontend while the backend normalizes differently; the backend should enforce the authoritative policy. If multiple languages or runtime versions handle verification, maintain a **fixed Unicode test suite** and track normalization library versions to catch differences caused by Unicode table updates.

## 8. UI and security risks to review

Unicode introduces characteristics that affect password usability:

| Situation | What can happen | How to handle |
| --- | --- | --- |
| Precomposed vs. combining accented characters | Display looks identical, yet underlying bytes differ | Apply NFC consistently if that is the chosen policy |
| Visually similar characters across scripts, e.g., Latin `a` and Cyrillic `а` | Hard for users to tell apart, yet distinct code points | Do not auto-merge during verification; provide reliable display/input |
| Invisible characters, control characters, or right-to-left text direction | Hard to see, copy, or edit passwords | Design UI to allow paste, controlled password visibility, and clear rules |
| Emoji or non-BMP characters | Frontend UTF-16 count differs from backend code-point count | Enforce consistent length checks; do not block merely due to UI counter mismatch |
| Leading/trailing spaces | A framework auto-trims and alters the password | Avoid auto-trim; verify exact string per policy |
| Long Unicode string exceeding byte limits | Some APIs, DBs, or libraries reject or silently truncate | Validate input on backend and return explicit errors |
| DB or logs using wrong encoding | Data corruption, secret leaks, or failed verification | Use proper Unicode encoding throughout transport/storage; never log passwords |

**Look-alike characters** and **invisible characters** can also be abused by attackers in usernames or phishing content. However, do not copy identifier anti-spoofing rules directly onto passwords. For usernames, preventing two visually identical identifiers may be a business requirement; for passwords, the priority is accurately verifying the exact secret the user registered.

Usability has security implications: if users cannot retype a Unicode passphrase on another keyboard, they may repeatedly reset passwords or fall back to short, common passwords. Support password managers, copy/paste, and privacy-respecting input inspection, while letting users set new passwords through a secure recovery flow.

## 9. End-to-end testing practice for Unicode flows

When testing, never use real user passwords. Use test accounts and synthetic fixtures, and confirm that registration, login, password change, and recovery all follow the same policy.

| Test input sample | Purpose | Expected behavior under illustrative NFC policy |
| --- | --- | --- |
| `MatKhauAnToan_2026` | Verify standard ASCII | Registers and verifies properly |
| `Mật khẩu tiếng Việt có dấu` | Verify Vietnamese, diacritics, and spaces | Accepted if meeting length/policy rules |
| `café` vs. `cafe` + combining acute accent | Verify canonical equivalence | After NFC, verifies identically |
| Unaccented `cafe` vs. `café` | Verify diacritics are not stripped | Must be distinct passwords |
| ` MatKhau ` vs. `MatKhau` | Verify no auto-trim | Must be distinct passwords |
| `ABC` vs. `abc` | Verify case sensitivity | Must be distinct passwords |
| `🔐` or multi-code-point emoji in passphrase | Verify UTF-8 and length counter | No errors or silent truncation; length follows policy |
| Password exceeding UTF-8 byte limit | Verify resource-exhaustion defense | Controlled rejection; no truncated hash saved |
| Unnormalized legacy hash vs. new NFC hash | Verify version migration | Verifies under record's policy; migrates after valid login |

Beyond functional tests, audit data paths:

- Frontend transmits passwords verbatim over HTTPS without case changes or truncation.
- Backend normalizes and validates under a unified policy regardless of UI language.
- Hashing library receives exact UTF-8 strings/bytes and generates unique salts; verification returns accurate results.
- Password change creates a fresh hash; neither raw nor normalized passwords are written to tables, logs, or error messages.
- Failed login handling, rate limiting, and MFA operate identically for Unicode and ASCII.
- Backups include hashes and metadata needed for verification recovery, without plaintext passwords or co-located keys/peppers that must stay separate.
- Auth services across platforms and versions pass the same test suite.

## 10. Case-study exercises

### Scenario A — Two devices typing the same letter

A user registers with precomposed `café`, then logs in from a device sending `e` + combining acute accent. It looks identical on screen, yet verification fails.

**Question:** What is the likely cause and where should the fix be applied?

**Hint:** Two different code/byte sequences. NFC can be applied on the backend **before hashing and verifying** if the system adopts that policy. Account for compatibility with existing hashes before changing behavior.

### Scenario B — Password truncated at 72 bytes

An application allows long Vietnamese passphrases, yet uses a bcrypt version that processes at most 72 bytes. Two strings differing only after byte 72 both verify successfully.

**Question:** Where is the bug?

**Hint:** Input limit is measured in bytes; the app allowed silent truncation, collapsing two distinct strings. Prevent silent truncation, control library behavior, and consider migrating to Argon2id with a compatibility/rehash plan.

### Scenario C — `trim()` in the UI

A user registers a passphrase with a trailing space, then fails to log in on a mobile app that calls `trim()`.

**Question:** Should the backend "fix" this by stripping all spaces?

**Hint:** No. That would alter many users' passwords. Remove out-of-policy trimming, unify behavior across all clients/backend, and plan remediation for affected accounts.

### Scenario D — Upgrading while forgetting legacy hashes

A system switches from unnormalized UTF-8 to NFC while replacing PBKDF2 with Argon2id. After release, some legacy accounts cannot log in.

**Question:** Why shouldn't you assume the algorithm change alone caused this?

**Hint:** There were **two independent changes**: hashing algorithm and input preprocessing. Identify each record's legacy policy, verify under its original policy, then rehash the entered password under the new policy after verification succeeds.

### Scenario E — Does Unicode guarantee a strong password?

One user picks a Vietnamese proper name with diacritics as their password, while another uses 20 randomly generated characters stored in a password manager.

**Question:** Is an accented Unicode password inherently stronger?

**Hint:** No. Unpredictability depends on the generation process and candidate distribution, not on containing non-ASCII characters. Good password hashing, unique salts, proper cost parameters, and strong password policies are all required.

## 11. Implementation takeaways

Allowing Unicode is a solid choice for **usability and linguistic inclusivity**, yet requires explicitly specifying the **normalization form**, **UTF-8 encoding**, **length limit units**, and **compatibility path for stored passwords**. Under the illustrative NFC policy, both registration and login apply NFC before calling Argon2id; the system preserves letter case, diacritics, and meaningful spaces without silently truncating input.

Unicode does not automatically make passwords hard to guess, nor does it replace password hashing. A secure login service pairs adequately unpredictable passwords or passphrases with properly configured Argon2id/bcrypt/scrypt/PBKDF2, unique salts, controlled hash upgrades, backup protection, and online defenses such as rate limiting and MFA. Above all, **a user entering the same secret must verify consistently across every device**, without inadvertently conflating distinct passwords.
