# Allowing spaces in passwords and passphrases

> **Chapter:** Passwords and passphrases
>
> **Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — designing password policies that help users create sufficiently strong secrets while storing and verifying them with secure password hashing against offline guessing. This lesson focuses on the decision to **allow spaces** and its implications for UI, input validation, hashing algorithms, and login.

## 1. Why should passwords be allowed to contain spaces?

Upon hearing the word *password*, many people picture a short string with no spaces, such as `X7!qP2#v`. In practice, users may also choose a **passphrase** — a phrase of multiple words separated by spaces that is easier to read, easier to remember, and potentially longer:

```text
Short password: X7!qP2#v
Passphrase:     giac mo xanh vuon troi mua
```

Both strings above are illustrative examples only, not for use as real passwords. A passphrase is **not automatically stronger** simply for having multiple words: famous sentences, song lyrics, familiar patterns, or predictable phrasing can still be guessed with dictionaries. However, **allowing spaces** gives users freedom to create long, varied passwords without replacing natural spaces with hard-to-remember special characters.

What matters is understanding that **a space is part of the password**, just like letters, digits, or punctuation. The system must never arbitrarily strip spaces or collapse consecutive spaces into one when receiving, hashing, or verifying passwords.

### Design goals

- Allow the ordinary space character `U+0020` in passwords, including **between words, at the beginning, at the end, and as multiple consecutive spaces**.
- Preserve the exact value set by the user across registration, login, password change, and password reset flows.
- Specify clearly how other *whitespace* characters—such as tabs, newlines, or special Unicode spaces—are handled; do not silently normalize them all into one without notice.
- Continue using **Argon2id or a dedicated password hashing algorithm** to store passwords; allowing spaces does not replace salts, computational cost, rate limiting, or MFA.

## 2. Which characters count as "spaces"?

In user interfaces, many characters look like spaces yet have distinct Unicode code points. An implementable policy must distinguish them.

| Character | Representation | Recommended rule | Reason |
| --- | --- | --- | --- |
| Ordinary space | `U+0020`, character ` ` | **Accept** at any position and preserve exact count. | The space entered with the Spacebar, natural for passphrases. |
| Non-breaking space | `U+00A0` (NBSP) | If the app supports Unicode, define acceptance clearly and **do not silently convert to `U+0020`**. | When copied from documents/web pages, the two look nearly identical yet produce different byte sequences. |
| Other Unicode spaces | E.g., `U+2003` (EM SPACE) | Apply a consistent Unicode policy; do not auto-collapse to an ordinary space. | Prevents registration and login from behaving differently. |
| Tab | `U+0009`, `\t` | Not required to be accepted like spaces; if disallowed, validate and report a clear error. | Control character; browsers may use Tab to move focus between fields. |
| Newlines | `U+000A`, `\n` and `U+000D`, `\r` | May be rejected by input policy; never silently strip/drop and continue. | Standard HTML password fields are not designed for multi-line input. |

**Most important minimum scope:** the ordinary space `U+0020` must be permitted in passwords. This does not mean every Unicode character classified as *whitespace* must be treated as equivalent.

For example, the following four passwords are **four distinct strings**:

```text
"mua tren pho"      # One space between words
"mua  tren pho"     # Two consecutive spaces between "mua" and "tren"
" mua tren pho"     # Leading space at start of string
"mua tren pho "     # Trailing space at end of string
```

If the system accepts all four, each string must be hashed and verified using **its exact value**. Never collapse them into the same string with `trim()`, `strip()`, or bulk whitespace replacement.

## 3. Do not `trim` passwords: a common bug from UI to server

For emails or display names, applications often strip accidental leading or trailing whitespace. That habit is **inappropriate for password fields**: removing a single character changes the secret the user is relying on.

```javascript
// WRONG: alters the secret before hashing or verifying.
const password = request.body.password.trim();

// WRONG: collapses consecutive spaces into a single space.
const password2 = request.body.password.replace(/\s+/g, " ");

// WRONG: strips all whitespace, corrupting passphrases.
const password3 = request.body.password.replace(/\s/g, "");

// RIGHT: validate data type, then preserve the character string verbatim.
const rawPassword = request.body.password;
if (typeof rawPassword !== "string") {
  throw new Error("Password must be a string");
}
// Pass rawPassword directly to policy validation and hash/verify.
```

Bugs can surface across multiple system layers:

| Layer | Mistake to avoid | Correct approach |
| --- | --- | --- |
| Web/mobile forms | Calling `.trim()` in `onChange`, `onBlur`, or before submission. | Pass the exact input value; allow typing and pasting spaces. |
| API/request validation | Schemas using `.trim()`, `.transform(v => v.trim())`, or "no whitespace" rules. | Validate **type, length, and genuinely disallowed characters** without modifying the value. |
| Authentication layer | Running `password.split(' ').join('')` or differing normalization between registration and login. | Use the same input handling policy across all flows; `verify` receives the exact candidate password. |
| Technology migration | Migrating to a new hashing algorithm and auto-collapsing spaces. | Preserve how legacy accounts interpret strings; rehash only from verified passwords. |
| Logging/telemetry | Logging raw passwords while debugging space-related bugs. | Use error codes and aggregate metrics; never log passwords, hashes, or partially masked strings. |

**Rejecting an input character** under a published policy differs from **silently modifying a password**. If a system only permits certain character classes, return an error so the user can correct it at creation time; never silently alter the secret they will later have to remember.

## 4. How do spaces relate to password hashing?

Dedicated password hashing functions accept the password as bytes (typically UTF-8) and compute a hash using a **unique random salt per creation** and computational cost parameters. An ordinary space has byte value `0x20` in UTF-8, so adding or removing a space changes the input bytes.

```mermaid
flowchart TD
    A["User sets passphrase containing spaces"] --> B["App preserves exact input value"]
    B --> C["Password hashing library: Argon2id + random salt"]
    C --> D["Store hash string and parameters in DB"]
    E["User logs in"] --> F["Preserve every entered space"]
    F --> G["Verify against stored hash string"]
    D --> G
    G --> H{"Match?"}
    H -->|Yes| I["Proceed with MFA/session policy"]
    H -->|No| J["Return generic authentication error"]
```

Different salts mean hashing **the same password** twice yields different outputs; therefore never compute a new hash and compare hash strings with `===`. Call the library's **verify** API with the candidate password and stored hash string. The library reads the salt and parameters from the stored hash to verify.

### Python example with Argon2id

The example below uses `argon2-cffi`:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, equivalent to 64 MiB
    parallelism=1,
)


def make_password_hash(raw_password: str) -> str:
    # Do not call .strip(), .lower(), or replace spaces.
    return password_hasher.hash(raw_password)


def password_matches(raw_candidate: str, stored_hash: str) -> bool:
    try:
        return password_hasher.verify(stored_hash, raw_candidate)
    except VerifyMismatchError:
        return False


passphrase = "bien xanh va nhung vi sao"
stored = make_password_hash(passphrase)

assert password_matches("bien xanh va nhung vi sao", stored)
assert not password_matches("bien  xanh va nhung vi sao", stored)
assert not password_matches("bien xanh va nhung vi sao ", stored)
```

The `memory_cost`, `time_cost`, and `parallelism` values here are illustrative; benchmark on real infrastructure to select appropriate settings. The library generates salts automatically; the application **never** stores the plaintext password. Tests use synthetic strings—never print or log real user passwords.

**Key distinction:** accepting spaces increases *the variety of valid password strings*; resisting offline cracking still depends on password quality, the algorithm (prefer Argon2id when suitable), salts, and work factors. `bcrypt`, `scrypt`, and `PBKDF2` can also verify passwords with spaces if input is preserved, though each has its own limits and configuration. In particular, many bcrypt implementations process only the **first 72 bytes** of a password — account for this limit when supporting long passphrases or accented Vietnamese text.

## 5. Designing a password policy that supports passphrases

Allowing spaces should go hand in hand with policies encouraging long, easy-to-enter passwords without pointless friction.

| Decision | Recommended implementation | Problem if done the opposite way |
| --- | --- | --- |
| Accept `U+0020` at any position | Avoid regex `^\S+$` or "password cannot contain spaces" errors. | Blocks valid passphrases. |
| Preserve leading/trailing and repeated spaces | Hash the exact entered string; no `trim` or `collapse`. | Silently alters passwords, breaks verification, or creates confusing rules. |
| Prioritize length over forced special characters | Set a minimum length suited to authentication strength; support at least 64 characters per modern guidance. | Forces users into short, hard-to-remember strings matching rigid templates. |
| Allow pasting passwords | Support password managers and long passphrases. | Hinders users from adopting long, random secrets. |
| Check weak/breached passwords | Compare against common or breached lists in a privacy-preserving manner. | A long yet common phrase remains easy to guess. |
| Avoid mishandling byte limits | Plan limits for algorithm and resources; reject overly long input explicitly rather than truncating. | Risks silent data truncation or CPU/RAM exhaustion. |

Example policy validation separated from hashing:

```javascript
function validateNewPassword(password) {
  if (typeof password !== "string") {
    return { ok: false, reason: "Password must be a string" };
  }

  // 15 code points is an example threshold for password-only authentication;
  // choose the real policy per applicable standards and authentication methods.
  const codePoints = Array.from(password);
  if (codePoints.length < 15) {
    return { ok: false, reason: "Password must be at least 15 characters long" };
  }

  // Technical limit against huge inputs; do not mutate the string with trim.
  const bytes = Buffer.byteLength(password, "utf8");
  if (bytes > 4096) {
    return { ok: false, reason: "Password exceeds size limit" };
  }

  return { ok: true, value: password };
}
```

The 15-character and 4,096-byte bounds in the example reflect **one policy choice and resource cap**, not mandatory settings for every service. When measuring length, distinguish *code points*, *graphemes* (user-perceived characters), and *UTF-8 bytes*: an accented Vietnamese letter can occupy multiple bytes, or even multiple code points. Ensure counting rules are communicated and enforced consistently across platforms.

## 6. Unicode, normalization, and visually similar spaces

In passwords containing Vietnamese or Unicode characters, strings can **look alike** yet carry different codes. For example, an accented letter may use a precomposed character or base letter plus combining mark; ordinary space `U+0020` differs from non-breaking space `U+00A0`.

```python
ordinary_space = "hoa sen"       # U+0020
nonbreaking_space = "hoa\u00a0sen"  # U+00A0

assert ordinary_space != nonbreaking_space
assert ordinary_space.encode("utf-8") != nonbreaking_space.encode("utf-8")
```

There are two separate concerns:

1. **Unicode normalization of combining characters:** some standards permit or recommend NFC normalization for Unicode characters prior to hashing. If applied, it must run **consistently from password creation through every verification**, be documented in policy, and maintain compatibility with existing hashes.
2. **Whitespace transformations:** do not use normalization or ad-hoc rules to auto-collapse multiple spaces into one. In particular, compatibility normalizations like NFKC can alter visually similar characters (including certain space characters), so evaluate impacts before deploying.

A new system might decide to apply NFC consistently to Unicode inputs while **still preserving leading/trailing ordinary spaces and repeated spaces**. An active production system should not change normalization rules abruptly: if password interpretation changes, existing hashes may stop verifying. When migrating policies, keep legacy verification working and provide a clear password upgrade/reset path.

## 7. UI and API behaviors to verify

### Password creation form

```html
<label for="password">Password or passphrase</label>
<input
  id="password"
  name="password"
  type="password"
  autocomplete="new-password"
  aria-describedby="password-help"
/>
<small id="password-help">
  Spaces are allowed, including at the start or end. Spaces are part of your password.
</small>
```

In a real UI, include labels and errors friendly to assistive technologies, a show/hide password toggle where appropriate, and a confirmation field if the workflow requires it. Avoid auto-lowercasing input, auto-correcting spaces, or disabling paste. If users accidentally enter a trailing space, the app can help them **inspect the value clearly** while setting the password (e.g., via password visibility toggle), but must never strip spaces on submission.

### API flows for registration, login, and password change

```text
REGISTRATION:
    receive password as a string
    check length, weak-password list, size limits
    preserve valid spaces
    compute hash(password) with fresh salt; store hash, never store password

LOGIN:
    receive password as a string, do not trim
    apply rate limiting and cap concurrent hashing tasks
    fetch account hash and run verify(password, stored_hash)
    if invalid: return generic error without revealing whether account exists
    if valid: optionally upgrade legacy hash using the entered password
    continue to MFA, account policy, and secure session issuance

CHANGE / RESET PASSWORD:
    apply the exact same whitespace and Unicode rules as registration
    create new hash with fresh salt; do not reuse the old password's hash
    revoke sessions or require re-authentication based on risk level
```

Rate limiting and MFA defend against **online** guessing; password hashing with salts and proper cost slows **offline** cracking if the hash table leaks. Both defense layers remain essential even when passwords contain multiple words and spaces.

## 8. Required test scenarios

When updating a policy to allow spaces, test end-to-end from form to API and database across registration, login, and password change.

| Case | Registered password | Login test input | Expected outcome |
| --- | --- | --- | --- |
| Spaces between words | `may trang troi xanh` | `may trang troi xanh` | Succeeds. |
| Two consecutive spaces | `may  trang troi xanh` | `may  trang troi xanh` | Succeeds. |
| Wrong number of spaces | `may  trang troi xanh` | `may trang troi xanh` | Fails. |
| Leading space | ` may trang troi xanh` | ` may trang troi xanh` | Succeeds. |
| Missing leading space | ` may trang troi xanh` | `may trang troi xanh` | Fails. |
| Trailing space | `may trang troi xanh ` | `may trang troi xanh ` | Succeeds. |
| Missing trailing space | `may trang troi xanh ` | `may trang troi xanh` | Fails. |
| Spaces only | `                ` | Same string | Checked against **weak-password policy**; normally rejected at creation rather than treated as strong because of spaces. |
| NBSP from copy/paste | `may\u00a0trang troi xanh` | `may trang troi xanh` | Follows Unicode policy; **must not treat both values as equal** unless governed by a published normalization rule. |

The examples above illustrate space handling; in actual tests, use strings meeting the service's required length. Never reuse these illustrative strings as user passwords.

### Commonly missed testing bugs

- **Frontend sends accurately, backend alters:** the UI preserves spaces, yet a middleware or validation schema calls `.trim()`.
- **Registration vs. login mismatch:** registration preserves `password` while login normalizes whitespace, locking users out despite typing what they set.
- **Login works, password change breaks:** the password update flow uses a different validator and silently strips trailing spaces.
- **ASCII-only tests:** bugs appear when copying NBSP from documents or typing Unicode across different IMEs.
- **Over-focusing on UX while forgetting security:** memorable passphrases still require proper hashing; never store passwords in local storage, logs, query strings, or analytics.

## 9. Real-world scenario: fixing a system that bans spaces

A legacy registration page applies regex `^\S+$`, and the backend calls `password.trim()` before invoking bcrypt. The engineering team wants to support passphrases with spaces and gradually migrate to Argon2id.

**Sensible sequence of actions:**

1. Remove the rule banning `U+0020` spaces on both UI and API; retain type, length, weak-password, and resource-size checks.
2. Remove all `.trim()`/whitespace-replacement calls across creation, verification, and password change flows. Write tests proving leading/trailing/repeated spaces **change the password**.
3. For legacy hashes, preserve compatible algorithm and verification behavior so existing users can still log in. Spaces stripped in the past cannot be recovered: **only hash the exact value the legacy system actually stored as a hash**.
4. Upon successful user verification, consider rehashing the just-verified password to Argon2id with a fresh salt and new parameters using a conditional update. If legacy normalization behavior affects login, design an explicit migration path instead of guessing the original password.
5. Update password guidance, test across web/mobile, and monitor login failure rates via aggregate metrics **containing no passwords**.

### Remember

Allowing spaces means **respecting the entire password string chosen by the user**. For ordinary spaces, preservation covers leading, trailing, and repeated consecutive spaces. This policy enables long passphrases, while real security still relies on unpredictable passwords, dedicated password hashing with salts and appropriate cost, and login flow protections.

**References:** [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), and [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). These references are useful for cross-checking password input rules, Unicode handling, length limits, and algorithm selection when deploying systems to production.
