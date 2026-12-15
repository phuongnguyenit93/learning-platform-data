# Minimum length of passwords and passphrases

## 1. Why specify a minimum length?

When a system lets users set a password, the **minimum password length** is the fewest characters the system accepts for a new password. This rule eliminates overly short passwords that are easy to guess, while enabling users to choose a **passphrase**: a phrase or multiple words combined into a login secret.

Length is one part of a password policy, not the sole measure of security. Two passwords of equal length can differ vastly in resistance to guessing. For example, `aaaaaaaaaaaaaaa` has 15 characters yet is extremely predictable; a passphrase built from **randomly and independently chosen** words can be much harder to guess.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the ultimate goal is storing and verifying passwords securely against offline cracking attacks. Minimum length belongs to the **quality of the user-chosen secret**; meanwhile, **password hashing** (Argon2id, scrypt, bcrypt, or PBKDF2), salts, and cost parameters raise the price of each guess if authentication data is leaked. Either side alone is insufficient.

> **Key takeaway:** Set a sufficiently high length threshold, allow long passwords/passphrases, reject known weak passwords, and use dedicated password hashing. Do not force users to add uppercase letters, digits, or special characters merely to satisfy a superficial rule.

## 2. Which attack types does length help defend against?

### Online and offline guessing

| Scenario | What does the attacker do? | How does minimum length help? | Accompanying defenses |
| --- | --- | --- | --- |
| **Online guessing** | Tries passwords via a login form or API | Eliminates overly short and common choices during password creation | Rate limiting, anomaly detection, MFA, safe error messages |
| **Offline cracking** | Obtains a copy of password hashes and tests passwords on their own hardware | Expands the candidate space **if the password is chosen unpredictably enough** | Unique salt per record; Argon2id/scrypt/bcrypt/PBKDF2 with appropriate cost |
| **Credential stuffing** | Tries password/account pairs taken from another breach | Length alone has limited effect because the password is already leaked | Block leaked passwords, encourage unique passwords per service, MFA |
| **Dictionary guessing** | Tries common passwords, song lyrics, names, familiar patterns | Length is effective only if users do not pick long yet predictable strings | Match against common/breached password lists, guide users toward random passphrases |

For offline attacks, the server cannot use rate limiting to restrict attempts on the attacker's hardware. At that point, password unpredictability and password hashing cost are the two decisive factors.

### Length and search space

Assume each character is selected **uniformly and independently** from a character set of `N` elements. For a string of `L` characters, the theoretical number of possibilities is:

\[
  S=N^L, \qquad H=L\log_2(N)\text{ bits}
\]

Where `H` is the theoretical entropy. For example, with a **truly randomly generated** string from 26 lowercase letters:

| Length | Possibilities `26^L` | Theoretical entropy |
| --- | --- | --- |
| 8 characters | Approximately `2.09 × 10^11` | 37.6 bits |
| 12 characters | Approximately `9.54 × 10^16` | 56.4 bits |
| 16 characters | Approximately `4.36 × 10^22` | 75.2 bits |

**The randomness assumption is mandatory for these numbers to hold meaning.** Passwords invented by humans are typically not chosen independently and uniformly; names, birth years, familiar words, keyboard patterns, or variants like appending `!2026` make the practical guessing space much smaller. Do not use this formula to assign an exact "security bit count" to self-chosen passwords.

## 3. What minimum length should you choose?

No single number fits every environment. An important practical baseline from **NIST SP 800-63B** (guidance for verifiers in digital identity systems) is:

| Password usage | Reference minimum threshold | Applicable condition |
| --- | ---: | --- |
| Password is the **sole authentication factor** | **15 characters** | Users can complete login using only a password |
| Password is always **one factor in multi-factor authentication** | **8 characters** | The system strictly requires a second factor across every relevant login path |
| Maximum length the system should support | **At least 64 characters** | Do not restrict users from choosing long passphrases due to UI or storage design |

This is a reference baseline for **password verifiers** based on deployment context, not a reason to automatically drop the minimum from 15 to 8 simply because an account "has MFA enabled." If there is a login, recovery, or fallback path allowing a standalone password, the system must still account for that path's risk. Internal policy, regulatory requirements, or application risk levels may set higher thresholds.

For example, a typical service that does not require MFA at login should consider a **15-character minimum for new passwords**. Even though this threshold rules out many short passwords, the system still needs to reject common, breached, or overly predictable passwords.

### Do not set the ceiling too low

Long passwords and passphrases need room to be entered, transmitted, processed, and hashed. A field allowing only 16 or 20 characters can force users into less convenient passwords or exclude passphrases with strong guessing resistance.

Accept at least 64 characters and preferably more, with a broad yet finite technical limit to prevent huge inputs from exhausting resources. For instance, an application might choose a ceiling of 256 **Unicode characters after normalization** once the processing pipeline has been tested. This limit is an implementation example, **not a universal NIST requirement**.

Ceilings across the UI, API, proxies, hashing library, and database must be consistent. Never silently truncate excess characters from a password.

## 4. Passwords and passphrases: is longer always better?

A **password** can be a short or long character string with letters, digits, spaces, and punctuation. A **passphrase** is typically multiple words combined into a more memorable string; it remains **a password** from the perspective of authentication and password hashing.

| Secret type | Illustrative example only | Notes |
| --- | --- | --- |
| Short, familiar pattern | `Minh123!` | Likely present in guessing dictionaries; may also fail length thresholds |
| Long but patterned string | `PasswordPassword2026!` | Long yet still predictable from common templates |
| Famous quote, song lyrics | A popular quotation | May be long yet can still appear in dictionaries and mangling rules |
| Randomly, independently chosen words | `den-buom-mua-dao-rung` | Potentially stronger if each word is randomly drawn from a large enough list; do not use this example as a real password |
| Password manager string | Randomly generated tool output | Suitable when memorization is unnecessary and no unreasonable limits apply |

One way to create a passphrase is to draw **independent random** words from a sufficiently large word list, rather than inventing a meaningful sentence. If the list contains `W` words and each word is chosen uniformly and independently, then for `k` words:

\[
  H=k\log_2(W)\text{ bits}
\]

**Model** example, not a security guarantee for every list: with `W = 7,776` words, 4 random words provide about **51.7 bits**, and 5 words about **64.6 bits** of theoretical entropy. Real-world strength also depends on random generator quality, word selection method, and whether the list is actually used as assumed.

Spaces and hyphens can make passphrases easier to read. They are part of the password if the user entered them; do not automatically strip, collapse, or replace them when storing or verifying.

## 5. How to count "characters" without corrupting passwords?

For ASCII-only passwords, character length and byte count match. With Vietnamese and Unicode, **user-perceived characters**, **Unicode code points**, and **UTF-8 bytes** can differ.

| Unit | Explanation | Why it matters |
| --- | --- | --- |
| **Unicode code point** | Each Unicode code value in a string | Can serve as a consistent counting unit for policy thresholds; Python `len(str)` counts code points |
| **Grapheme cluster** | A character a user normally perceives as a single unit | A letter with a combining accent or a compound emoji may contain multiple code points |
| **UTF-8 byte** | Size after encoding the string | Determines input size in some libraries, especially bcrypt's byte limits |
| **UTF-16 unit** | String representation in some runtimes or UIs | JavaScript `.length` counts UTF-16 code units, which can differ from code point count |

For example, the letter `é` can be represented by one precomposed code point (`U+00E9`) or two code points (`e` and combining acute accent `U+0301`). Both can look identical while producing different byte sequences. Composite emojis combining multiple people or symbols can also span multiple code points even though users see one glyph.

To avoid input/verification errors, the policy must define consistent Unicode handling; **NFC normalization** before checking length and hashing is a common choice aligned with NIST Unicode guidance. When checking by code point, count after that exact normalization during **password creation, change, reset, and login**.

Python example:

```python
import unicodedata

composed = "\u00e9"       # é: 1 code point
decomposed = "e\u0301"    # e + combining acute accent: 2 code points

assert len(composed) == 1
assert len(decomposed) == 2
assert unicodedata.normalize("NFC", decomposed) == composed

text = unicodedata.normalize("NFC", decomposed)
code_points = len(text)           # 1
utf8_bytes = len(text.encode("utf-8"))  # 2 bytes
```

**Avoid surprising transformations:**

- Do not automatically `strip()` leading/trailing spaces, remove diacritics, lowercase the whole string, or collapse multiple spaces into one. These operations can merge two distinct passwords into one or lock users out.
- If choosing to use Unicode normalization, standardize the version and handling across services; when changing rules on an existing system, plan compatibility so stored hashes do not become unverifiable.
- Do not rely solely on browser-side character counters. The server API must validate on its own, and UI counters should match to avoid contradictory messages.
- Do not equate the **72-byte** limit of many bcrypt implementations with **72 characters**. A passphrase with Vietnamese text or emoji can hit the byte limit sooner than expected. Understand library behavior (truncate, reject, or handle specially); preferably pick an algorithm and interface that never silently lose data.

## 6. Minimum length does not replace weak-password checks

Consider the long string `123456789012345`: it reaches 15 characters yet follows a predictable digit pattern. An attacker will typically try breached passwords, keyboard walks, familiar phrases, and variants based on the service name and current year before brute-forcing all random combinations.

Therefore, the system should:

1. **Check length** against the chosen policy.
2. **Compare against lists of breached, common, and predictable passwords**, including variants tied to the application name or username where appropriate. List sources must be kept current and handled in a way that protects user data.
3. **Allow pasting and password managers** so users can adopt long, unique secrets for every service.
4. **Avoid formulaic composition rules** like "at least one uppercase, one lowercase, one digit, and one symbol" if they push users into predictable templates.
5. **Avoid arbitrary periodic rotation**. Password changes should have a concrete trigger such as evidence of exposure, high risk, or specific system requirements.

Key distinction: a *blocklist* and password hashing solve two different problems. A blocklist seeks to stop users from **choosing easily guessable secrets**; password hashing makes each candidate check against leaked hashes **resource-intensive**.

## 7. Implementation example for length validation and hash storage

The Python example below illustrates a reference policy: 15 characters for password-only authentication, 8 characters if **MFA is guaranteed across all corresponding authentication paths**, and up to 256 code points after NFC normalization. The app uses Argon2id via `argon2-cffi`, generating a unique salt per hash.

This is an educational example. `BLOCKED_EXAMPLES` is tiny to demonstrate checking logic; production systems must use comprehensive, updated breach datasets in a privacy-preserving way.

```python
# Install: pip install argon2-cffi
import unicodedata
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_SINGLE_FACTOR = 15
MIN_WITH_MFA = 8
MAX_CODE_POINTS = 256

BLOCKED_EXAMPLES = {
    "password", "passwordpassword2026!", "123456789012345",
}

hasher = PasswordHasher()  # Benchmark and choose costs for real infrastructure.


def normalize_password(password: str) -> str:
    # Do not strip spaces, do not alter letter case.
    return unicodedata.normalize("NFC", password)


def validate_new_password(raw_password: str, *, mfa_enforced: bool) -> str:
    password = normalize_password(raw_password)
    minimum = MIN_WITH_MFA if mfa_enforced else MIN_SINGLE_FACTOR

    if len(password) < minimum:
        raise ValueError(f"Password must be at least {minimum} characters.")
    if len(password) > MAX_CODE_POINTS:
        raise ValueError(f"Password may be at most {MAX_CODE_POINTS} characters.")

    # Minimal example only: replace with real breached-list checking.
    if password.casefold() in BLOCKED_EXAMPLES:
        raise ValueError("Please choose a harder-to-guess password.")
    return password


def create_password_hash(raw_password: str, *, mfa_enforced: bool) -> str:
    password = validate_new_password(
        raw_password, mfa_enforced=mfa_enforced
    )
    return hasher.hash(password)  # Fresh random salt on every hash.


def verify_existing_password(raw_password: str, stored_hash: str) -> bool:
    # Do not apply the new length policy to stored passwords:
    # legacy accounts may need a separate upgrade path.
    password = normalize_password(raw_password)
    try:
        return hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False
```

Several points to clarify for production deployment:

- `mfa_enforced` is the result of a **server-side security determination**, not a browser-supplied flag. If any login path does not enforce MFA, apply the single-factor policy.
- The same `validate_new_password()` function should be used across **registration, password change, and password reset**; avoid giving each endpoint its own threshold.
- `verify_existing_password()` does not enforce the new minimum length because a valid legacy password might not satisfy the updated policy. Provide a sensible upgrade path instead of accidentally locking users out upon rollout.
- Password data must be protected in transit via TLS and never logged; after hashing, store only the library output. When changing a password, generate a fresh salt and update the hash atomically.
- Defaults of `PasswordHasher()` can change across library versions; manage configuration explicitly, measure latency/memory, and decide when to rehash after successful verification.
- If the system holds pre-existing hashes created under different Unicode rules, **do not arbitrarily alter** their verification logic. Store metadata or maintain a compatible verification path, then migrate safely.

## 8. Designing forms so users actually choose long passwords

The right policy can fail if the interface prevents users from entering suitable passwords.

| Poor design | Recommended design |
| --- | --- |
| Accepting at most 20 characters | Support long passphrases (at least 64 characters) |
| Arbitrarily banning spaces or Vietnamese diacritics | Allow printable characters, spaces, and Unicode within supported bounds |
| Blocking paste in the password field | Allow paste, autofill, and password managers |
| Forcing rotation every 30 days without risk signals | Require changes on evidence of compromise or clear justification |
| Requiring uppercase, digits, symbols in a fixed pattern | Guide toward length, avoid breached passwords, encourage unique secrets |
| Showing "Too weak" without explanation | Clearly communicate minimum threshold, rejection reason, and how to improve |
| Silently truncating excess characters | Reject with a clear message or raise system limits |

Reference form helper text: **"Use at least 15 characters; you can combine multiple words into a passphrase. Avoid common passwords or passwords used on other services."**

Provide a show/hide password toggle, support pasting from password managers, and give length feedback as the user types without sending the password to analytics. Avoid letting "strength meters" create a false sense of security: a string meeting the length threshold is not necessarily dictionary-resistant.

## 9. Testing and edge cases

A functional test suite should cover the following cases:

| Case | Expected outcome |
| --- | --- |
| 14-code-point password, password-only login, threshold 15 | Rejected with a minimum-15 message |
| 15-code-point password matching a common password | Rejected due to blocklist |
| 15-code-point password not in the blocklist | Passes those **two** checks; does not automatically guarantee security in all cases |
| Valid passphrase containing multiple spaces | Spaces preserved when hashing and verifying |
| Precomposed Unicode string and NFC-equivalent decomposed string | Normalized and counted consistently across registration/login |
| String with multi-code-point emoji | UI and server count consistently per policy |
| Password exceeding 72 bytes on a legacy bcrypt system | Must not silently truncate; library behavior detected and handled |
| Password created validly while MFA was on, then MFA disabled | Re-evaluate single-factor login requirements; do not silently lower protection |
| Account with legacy hash created under prior length rules | Has verification path and upgrade plan; account not accidentally locked out |
| Very long input or many concurrent requests | Reasonable resource limits applied to avoid overloading the hasher |

These tests matter because bugs in Unicode characters or input handling can turn a theoretically sound policy into a broken user experience or an authentication flaw.

## 10. Combining length with salt, cost, and other defenses

To defend against password compromise, look at the full chain:

```mermaid
flowchart TD
    A["User chooses password or passphrase"] --> C["Consistent Unicode normalization"]
    C --> B["Length check + blocklist"]
    B -->|"Passes"| D["Argon2id/scrypt/bcrypt/PBKDF2<br/>random salt + cost parameters"]
    D --> E["Store hash, salt, and parameters<br/>do not store plaintext password"]
    F["User logs in"] --> G["Normalize input + rate limiting"]
    G --> H["Verify hash using library"]
    E --> H
    H -->|"Matches"| I["MFA + risk monitoring"]
    I --> J["Issue secure session if eligible"]
```

Normalization rules are applied **before checking length and blocklists**, and also during verification. Never use two different input interpretations between validation and hashing.

A system may choose Argon2id for its ability to tune cost across **memory, time, and parallelism**. With scrypt, memory cost is likewise an important property; bcrypt has a cost parameter and byte-based input constraints; PBKDF2 relies on iteration count and HMAC variant. Parameters must be benchmarked on real infrastructure and upgraded over time.

A unique random salt per hash prevents reusing precomputed tables (like rainbow tables) across multiple accounts. However, salt **does not turn a weak password into a strong one**. Conversely, a long enough passphrase does not mean the system is allowed to store `SHA256(password)` or use reversible encryption instead of password hashing.

When hashing costs increase, do not verify a password by **re-hashing with a new salt and directly comparing two hash strings**. Use the library's `verify` API with the stored salt and parameters; if the old configuration needs an upgrade, rehash only after verification succeeds.

## 11. Rolling out a new policy on a live system

Suppose a legacy system required only 8 characters and now wants to raise the requirement to 15 characters for single-factor login. Policy changes should avoid locking existing users out:

1. **Enforce the new threshold** on subsequent registrations, password changes, and password resets.
2. **Maintain a compatible verification path** for existing passwords unless a security incident requires revocation; do not re-check the new minimum length when logging in with a legacy hash.
3. **Clearly communicate the policy** and give users time to choose new passphrases; prioritize password manager support.
4. **Audit hash storage algorithms:** if currently using raw MD5/SHA-1/SHA-256 directly, plan an upgrade to Argon2id/scrypt/bcrypt/PBKDF2. Changing the length threshold does not fix weak stored hashes.
5. **Monitor operational signals** such as registration errors, password change failures, recovery requests, and verification latency; do not collect or log passwords to measure actual lengths.
6. If there is **evidence that passwords or hashes were leaked**, run the appropriate revocation/reset procedure. Do not confuse raising the length threshold with invalidating stolen secrets.

Specifically for legacy bcrypt, thoroughly verify the 72-byte limit before expanding policies to long Unicode passphrases; do not let the UI display "accepted" while the hashing library only processes part of the string.

## 12. Common misconceptions

**"15 characters is always safer than 12 characters."** Not unconditionally. A highly predictable 15-character password can be weaker than a randomly generated 12-character string. Minimum thresholds act as a barrier against overly short choices, not a guarantee of entropy.

**"A long passphrase can be taken from a famous poem."** Not recommended. Famous quotes can appear in guessing dictionaries; words should be chosen randomly and independently when using the multi-word passphrase approach.

**"If uppercase, digits, and symbols are required, length can be ignored."** False. Composition formulas easily lead to `Name+Year+!` patterns. Prioritize length and blocklists; requiring multiple character classes does not replace an unpredictable secret.

**"Once MFA is enabled, every account only needs 8 characters."** Not necessarily. You must verify whether MFA is enforced on every authentication path and assess specific risk requirements; systems may choose a higher threshold.

**"64 characters is a mandatory maximum limit."** False. Guidance states systems should **support at least** this length; applications can support more with reasonable resource limits.

**"72 bytes of bcrypt means 72 Vietnamese characters."** False. UTF-8 byte length and character count can differ; silent truncation is unacceptable.

**"With a salt and Argon2id, `123456789012345` is good enough."** False. Attackers can still guess overly common strings; salt and hashing cost only change the expense of each attempt.

## 13. Minimum length policy checklist

- [ ] Determine whether login paths are single-factor or enforced multi-factor; choose appropriate thresholds (NIST 15/8-character reference).
- [ ] Accept long passwords and passphrases, at least 64 characters; never silently truncate.
- [ ] Standardize Unicode normalization and character counting across UI, API, registration, and login.
- [ ] Check blocklists for common, breached, or predictable passwords; do not rely solely on length.
- [ ] Support paste, autofill, password managers, and spaces/Unicode where supported by the environment.
- [ ] Avoid enforcing uppercase/digit/symbol rules purely for superficial "complexity."
- [ ] Use dedicated password hashing with random salts and benchmarked cost parameters.
- [ ] Check the **byte** limits of the hashing library, especially with bcrypt and Unicode passphrases.
- [ ] Plan compatibility and upgrades for legacy passwords/hashes when updating policy.
- [ ] Protect online login with rate limiting, MFA, and anomaly monitoring.

## 14. Self-check questions

1. **Why isn't `aaaaaaaaaaaaaaa` a strong password despite having 15 characters?** Because it is highly predictable; length is not synonymous with randomness or entropy.
2. **Why must the system accept at least 64 characters?** To avoid excluding long passwords/passphrases and secrets generated by password managers.
3. **Should the 8-character MFA threshold automatically apply if users can disable MFA?** No; all login paths and actual protection requirements must be evaluated.
4. **Is a Vietnamese character with diacritics always one UTF-8 byte?** No. Code points, grapheme clusters, and bytes are different units.
5. **Why is blocking breached passwords still necessary when a 15-character minimum is set?** Because many long passwords still appear in guessing dictionaries or past data breaches.
6. **Does raising the minimum threshold from 8 to 15 automatically improve the security of already stored hashes?** No. Legacy hashes and passwords still need evaluation and planned upgrades; the new length only governs newly created or changed passwords.

**Remember:** Minimum length is an **input quality barrier** for passwords and passphrases. It works best when the system allows long secrets, uses blocklists to reject predictable choices, handles Unicode consistently, and stores passwords with a dedicated algorithm using salts and appropriate computational cost.
