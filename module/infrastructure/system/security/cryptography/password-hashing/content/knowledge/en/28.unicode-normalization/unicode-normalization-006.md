# Client and Server Differences in Unicode Normalization for Passwords

## 1. Why Does the Same Visually Identical Password Fail to Log In?

A user may register in a web browser, then log in on a mobile app or another frontend version. They type a password that **looks identical on screen**, yet the server reports a mismatch. Sometimes the issue is not Argon2id, bcrypt, or the database, but that **client and server transformed or encoded the Unicode string in different ways**.

Example of two strings that render nearly identically:

~~~text
String A: "Café"    = U+0043 U+0061 U+0066 U+00E9
String B: "Café"   = U+0043 U+0061 U+0066 U+0065 U+0301
                                      e     combining acute accent
~~~

In string A, the final character is **precomposed é** (`U+00E9`). In string B, it is **e** (`U+0065`) followed by a **combining acute accent** (`U+0301`). Most fonts render them very similarly, yet the code sequences and UTF-8 bytes **differ** without a shared normalization rule:

~~~text
UTF-8 of precomposed "é": C3 A9
UTF-8 of "e" + U+0301:    65 CC 81
~~~

With **password hashing**, even a one-byte input difference normally yields a different verifier. If the account stores a hash of string A while the mobile app sends string B, a *non-normalizing* verification will fail to match. If only one client normalizes while other clients do not, bugs appear inconsistently across registration, login, password change, and password reset.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, salting, tuning costs, upgrading hashes, and protecting login. The **"Client and Server Differences"** topic explains why **those components only work reliably when adhering to a single clearly defined Unicode handling rule**.

> **Core principle:** Unicode handling for passwords is a **decision about the meaning of the secret**, not string prettification. The server must be the authoritative enforcer, applying the **same rule at creation and verification** and maintaining compatibility with verifiers stored prior to policy changes.

## 2. Four Length Concepts to Distinguish

Unicode is not simply "one byte per character." There are at least four units that programming languages or UIs may use:

| Unit | Meaning | Example |
| --- | --- | --- |
| **Grapheme cluster** | A character cluster a user perceives as one displayed character | `e` + combining acute accent usually displays as one cluster |
| **Unicode code point** | A Unicode code value such as `U+00E9` or `U+1F512` | Python `len()` on a normal string counts code points |
| **UTF-16 code unit** | 16-bit unit used in JavaScript string representation | JavaScript `string.length` counts code units; non-BMP emojis usually take two |
| **UTF-8 byte** | Actual bytes when UTF-8 encoded for KDF/protocol | NFC `"é"` takes two bytes; NFD `"e\u0301"` takes three |

Examples testable in programming languages:

| String | Code Points | UTF-16 Code Units | UTF-8 Bytes | Typical Displayed Clusters |
| --- | ---: | ---: | ---: | ---: |
| `"abc"` | 3 | 3 | 3 | 3 |
| `"é"` precomposed | 1 | 1 | 2 | 1 |
| `"e\u0301"` decomposed | 2 | 2 | 3 | 1 |
| `"🔐"` | 1 | 2 | 4 | 1 |
| `"👩‍💻"` | 3 | 5 | 11 | 1 |

In the last emoji row, the string is **woman** + **zero-width joiner (ZWJ)** + **laptop**, typically rendered as one combined emoji. Rendering depends on font, platform, and Unicode version; the **displayed cluster** count here is the common interpretation, not a guarantee that every device draws it identically.

### Common Mistakes in Length Rules

A JavaScript frontend using `password.length` measures **UTF-16 code units**. A Python backend using `len(password)` measures **Unicode code points**. A KDF library or bcrypt input cap typically cares about **UTF-8 byte count**.

If all three layers display "maximum 72 characters" while actually measuring three different units, users can pass the form only to be rejected at the API — or worse, suffer **secret truncation** in a legacy library. Policy must state explicitly whether it limits **bytes, code points, or graphemes**.

**Never use the password hash database column length as the password length limit.** An Argon2id PHC string or encoded bcrypt string has a size unrelated to the input password.

## 3. How Do NFC, NFD, NFKC, and NFKD Differ?

Unicode defines *normalization forms* to convert certain equivalent representations into a deterministic form.

| Form | Name | What Matters for Passwords |
| --- | --- | --- |
| **NFC** | Canonical Composition | Merges canonically equivalent sequences into composed forms where possible, e.g., `e + ◌́` becomes `é` |
| **NFD** | Canonical Decomposition | Decomposes precomposed forms into base character + combining marks |
| **NFKC** | Compatibility Composition | Also collapses **certain compatibility characters** such as fullwidth or special presentations; can treat distinct secrets as equivalent |
| **NFKD** | Compatibility Decomposition | Decomposes both canonical and compatibility equivalents |

Example:

~~~text
NFC("Cafe\u0301")  -> "Café"     # canonical equivalence
NFD("Café")       -> "Cafe\u0301" # canonical decomposition

NFKC("ＡＢＣ１２３") -> "ABC123" # fullwidth chars -> ASCII
NFKC("①")         -> "1"      # compatibility equivalence example
~~~

The arrows represent intentional transformations, not an entropy-increasing algorithm. **NFKC/NFKD can alter distinctions users thought they created**: two different strings become the same KDF input. NFC also makes certain different byte representations equivalent, yet within a narrower scope via canonical equivalence.

### Must Every System Use NFC?

**There is no universal answer that "adding `normalize("NFC")` everywhere solves it."** Some systems pick NFC for new Unicode passwords to avoid canonically equivalent input errors; others preserve the exact byte sequence sent to the server. The decision must align with applicable standards, product requirements, and existing data.

More important than the specific normalization form name is to:

1. Choose **one clear rule** and document its scope.
2. Apply the rule on the **server** before creating a verifier and before verifying.
3. Store the **rule version** for credentials that may have been created differently.
4. Never arbitrarily alter rules for existing hashes without a migration plan.

**NFC is not lowercase, casefold, trim, diacritic stripping, or NFKC.** Never tack those steps on just to "help users avoid typos."

## 4. Differences Across Browsers, Mobile, CLI, and Backend

Many systems have diverse password entry points and request pipelines:

| Component | Behavior That Can Cause Differences | Mitigation |
| --- | --- | --- |
| **Browser / JavaScript** | `.length` counts UTF-16 code units; `.normalize()` alters strings if invoked | Do not rely on client validation; send input per contract and let server decide |
| **Mobile iOS/Android** | Keyboards, IMEs, and accent input can yield different code sequences despite looking identical | Test on real devices/keyboards; never silently alter passwords |
| **Password manager** | Typically autofills exact saved string, yet copy/paste or apps can transform it | Support paste/autofill; preserve entered data |
| **CLI / SDK** | Languages and libraries have different encoding/normalization defaults | Define a UTF-8 API contract; use consistent client SDKs |
| **Python Backend** | `len(str)` counts code points; `unicodedata.normalize()` is explicit | Centralize validation and canonicalization in one function |
| **Java/Node/Go Backend** | String types, normalization APIs, and encodings differ | Run cross-language tests with the same input/byte vector suite |
| **Database / ORM** | Collation, column types, serialization, or trim/lower on some fields | Never reformat verifiers; store raw hash strings and metadata |
| **Reverse proxy / API gateway** | Body decoding, content types, and size limits can differ | Enforce valid UTF-8, consistent errors, and never normalize passwords at the gateway |

**Never assume** every browser automatically converts passwords to NFC, or that every mobile keyboard always emits NFD. Actual behavior depends on the input method, application, and written code. Hence the right practice is to **measure and test the data the server actually receives**, rather than relying on visual appearance.

### Distinguishing Email Policy from Password Policy

Email/username may require **canonicalization for identity lookup** and preventing duplicate accounts. A password is an **authentication secret**, not a search key. Never apply `canonicalizeEmail()` or `stripAccents()` to passwords.

A classic mistake is sharing a single `normalizeInput()` helper across email, display name, and password. That helper may lowercase or trim for email, yet for passwords it silently mutates the secret and causes compatibility bugs.

## 5. Data Flow from Keyboard to Password KDF

To locate client/server discrepancies, trace the full path:

~~~mermaid
flowchart TD
    A["Keyboard / IME / password manager"] --> B["DOM or native input"]
    B --> C{"Does client alter string?"}
    C -->|"trim/lower/normalize"| D["Transformed string"]
    C -->|"preserve as-is"| E["Original input string"]
    D --> F["JSON / form body over TLS"]
    E --> F
    F --> G["Server parses UTF-8 and validates data type"]
    G --> H["Apply Unicode rule per credential policy"]
    H --> I["Encode UTF-8 bytes per KDF library"]
    I --> J["Argon2id / scrypt / bcrypt / PBKDF2"]
    J --> K["Hash/salt/cost stored in database"]
~~~

A system can introduce divergence at many points:

- **Before sending:** client calls `trim()`, `toLowerCase()`, or `normalize("NFC")`.
- **During serialization:** client sends JSON string, form URL-encoded, or raw bytes with another encoding.
- **When parsing:** backend decodes with a different codec or replaces invalid characters.
- **Before KDF:** one service normalizes while another stays raw; one applies a pepper pre-hash with a different rule.
- **On verify:** login uses different code than registration/password reset.

**TLS must be used** to protect passwords in transit, yet TLS does not make two Unicode strings byte-equivalent. TLS does not fix normalization bugs.

### An Invariant to Verify

If policy defines the secret-processing function as \(P\), registration and login must apply the same:

\[
\text{verifier}=\operatorname{PasswordKDF}(P(x),\text{salt},\text{cost})
\]

\[
\text{verify input} = P(y)
\]

For user-supplied string `x` at registration and `y` at login, the system can verify consistently only if **the exact same definition of \(P\)** is used and libraries process input bytes consistently. The verifier's salt/cost must come from the stored record, never regenerated randomly on verify.

## 6. Client-Side Transformations That Commonly Cause Bugs

| Transformation | Example | Problem |
| --- | --- | --- |
| `password.trim()` | `"  bí-mật "` becomes `"bí-mật"` | Drops spaces that are part of the password |
| `password.toLowerCase()` | `"Secret"` becomes `"secret"` | Makes secrets differing in case equivalent |
| `password.normalize("NFKC")` | `"ＡＢＣ"` becomes `"ABC"` | Collapses compatibility chars outside NFC scope if server uses another rule |
| Auto-stripping Unicode accents | `"Café"` becomes `"Cafe"` | Changes secret content and reduces distinguishability |
| Stripping zero-width/format chars | Deleting ZWJ in composite emojis | Alters user-entered string; not all invisible chars are meaningless |
| Slicing via JS `.slice(0, n)` | Cutting mid-surrogate pair | Creates invalid strings or a different secret |
| Auto-inserting spaces while typing | Keyboard/autocorrect | Server may receive a different string than user expects |
| Differing rules across two forms | Register NFC-normalizes, login sends raw | Account may only log in from one client |

**Design rule:** Avoid **implicit** transformations on passwords. If the organization chooses NFC per an approved standard, apply it on the backend under one policy across all endpoints, with a plan for existing data. Clients may perform **UX validation**, but never act as the source of truth.

### How Should Confirm-Password Comparisons Work?

If a product has a "Confirm password" field, decide explicitly:

- Comparing **raw strings** detects if the user entered two different Unicode representations.
- Comparing **after the approved NFC rule** permits two canonically equivalent strings despite differing raw inputs.

Never pick one approach casually on the client while the server uses another. Most importantly, **the secret stored follows the server-confirmed policy**, and users receive clear guidance when input is rejected.

## 7. Choosing a Policy: Keep Raw UTF-8 or Normalize with NFC?

Two common paths, each with trade-offs:

| Policy | Create and Verify | Benefits | Risks / Caveats |
| --- | --- | --- | --- |
| **Raw UTF-8** | No Unicode normalization; hash exact UTF-8 bytes submitted | Preserves exact Unicode code distinction of passwords | Two canonically equivalent strings may fail to match |
| **Versioned NFC** | NFC-normalize before KDF for both create and verify | Reduces errors between precomposed and canonically decomposed forms | Previously distinct inputs become equivalent; requires migration |
| **Versioned NFKC** | Compatibility-normalize before KDF | Also merges certain stylistic/fullwidth variants | Can make distinct secrets identical; demands strict evaluation |
| **Arbitrary per-client transforms** | Each app picks trim/lower/NFC | Quick to hack into a form | **Unacceptable**: inconsistent and unmanageable |

A defensible choice is **NFC for new passwords** if internal standards agree, using an explicit policy identifier and byte-level tests. However, **never apply NFC retroactively to all historical hashes**: raw-UTF-8-stored passwords can fail to verify.

**Do not normalize to "increase security" in the sense of adding entropy.** Normalization maps multiple representations to a common form; it can improve compatibility yet **adds zero entropy** to a password.

### Why Not Default to NFKC?

NFKC can convert certain compatibility characters into different letters/digits; while helpful for some identifiers, it can **shrink the space of distinguishable secrets** in a password system. If NFKC is used, it needs a risk model, documentation of expected mappings, and Unicode testing — not just a single line of code.

**Do not treat avoiding normalization as categorically wrong.** What is mandatory is having a consistent, intentional rule and a compatibility roadmap when changing it.

## 8. Validation Must Account for Both Before and After Normalization

For new passwords, the server must enforce resource caps and length policies. When normalization is permitted, **code point and byte counts can change**.

An illustrative pipeline:

1. Verify input is a **string**, not a number/array/JSON object.
2. Cap raw request/body size **before parsing** to prevent DoS.
3. Decode UTF-8 **strictly**; never silently replace bad bytes with replacement characters.
4. Cap raw password size in bytes to block oversized payloads.
5. Apply the **chosen Unicode rule** (e.g., NFC) on the server.
6. Re-check **post-normalization UTF-8 byte length**; transformations can alter length.
7. For **new passwords**, check length policy and denylist/breached-passwords on the policy-processed value.
8. If valid, generate a password hash via an approved library with a **unique salt and benchmarked cost**.
9. At **login**, apply the **stored record's rule**, then verify with the password KDF library; do not arbitrarily enforce new minimum lengths against legacy credentials.

### Never Truncate Oversized Passwords

**Explicitly reject** inputs exceeding technical limits. Never use `slice(0, 72)`, `substring(0, 128)`, or `password[:128]` to auto-truncate and hash, as truncation turns distinct secrets into identical inputs and makes client/server behavior unpredictable.

The **password byte input** limit differs from the **database verifier string** limit. For example, an Argon2id PHC string may be around a hundred characters long while revealing nothing about how many graphemes or bytes the password had.

## 9. JavaScript Example: Observing Differences Without Modifying Passwords

JavaScript provides `String.prototype.normalize()` and `TextEncoder`, helping frontend developers **understand** why `.length` does not equal the UTF-8 size the server receives.

~~~javascript
const composed = "Caf\u00e9";
const decomposed = "Cafe\u0301";
const encoder = new TextEncoder();

console.assert(composed !== decomposed); // raw strings differ
console.assert(composed.normalize("NFC") === decomposed.normalize("NFC"));
console.assert(composed.length === 4);
console.assert(decomposed.length === 5);
console.assert(encoder.encode(composed).length === 5);
console.assert(encoder.encode(decomposed).length === 6);

const lockEmoji = "🔐";
console.assert(lockEmoji.length === 2);       // UTF-16 code units
console.assert([...lockEmoji].length === 1);  // Unicode code points
console.assert(encoder.encode(lockEmoji).length === 4);

function previewPasswordPolicy(value) {
  if (typeof value !== "string") {
    return { validType: false };
  }
  const nfc = value.normalize("NFC");
  return {
    validType: true,
    inputUtf16Units: value.length,
    effectiveCodePoints: [...nfc].length,
    effectiveUtf8Bytes: encoder.encode(nfc).length,
    // Illustrative cap, DOES NOT replace server validation.
    withinExampleByteLimit: encoder.encode(nfc).length <= 4096,
  };
}

console.assert(previewPasswordPolicy("🔐").effectiveCodePoints === 1);
~~~

**Important notes:**

- `previewPasswordPolicy()` is **solely for understanding/displaying UI hints**; its checks can be bypassed by forged requests. The server must still validate.
- The code **does not alter the user's password** or log password values.
- `TextEncoder` encodes into UTF-8. For JavaScript strings containing invalid **unpaired surrogates**, transcoding behavior may differ from a strict backend decoder. The server must have a policy to reject invalid Unicode inputs rather than fixing them silently.
- Numbers like 4096 bytes and assertions are **to demonstrate the API**, not universal mandatory thresholds.
- For combining characters or ZWJ emojis, `[...value].length` **does not equal** user-perceived grapheme count. If policy requires counting graphemes, use an appropriate segmentation library/algorithm and dedicated tests.

### Web Forms Avoiding Surprising Mutations

~~~html
<form method="post" action="/account/change-password">
  <label for="new-password">New password</label>
  <input
    id="new-password"
    name="new_password"
    type="password"
    autocomplete="new-password"
    autocapitalize="off"
    spellcheck="false"
  >
  <button type="submit">Change password</button>
</form>
~~~

These attributes **support input UX** yet do not guarantee every keyboard or browser behaves identically. Real endpoints require HTTPS, CSRF protection for cookie-based forms, rate limiting, and re-verification of current password/MFA where appropriate. **Never place passwords in URLs, analytics, or console logs.**

## 10. Python Example: Storing and Verifying Under the Same Unicode Rule

Python provides `unicodedata.normalize()`; Argon2id can be called via `argon2-cffi`. The example below illustrates **two explicit policies**:

- `raw-utf8-v1`: no normalization, for legacy records known to have been stored as raw UTF-8.
- `nfc-utf8-v2`: NFC for **new passwords** and when verifying v2 records.

**Store `unicode_rule` alongside the verifier.** An Argon2id PHC string holds the algorithm, salt, and cost, yet **does not tell you** how the application normalized the password before the KDF.

~~~python
# Install: python -m pip install argon2-cffi
import unicodedata
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

MAX_INPUT_BYTES = 4096      # Illustrative: must choose per policy.
MIN_NEW_CODEPOINTS = 12     # Illustrative, not a universal standard.
NEW_UNICODE_RULE = "nfc-utf8-v2"
LEGACY_UNICODE_RULE = "raw-utf8-v1"

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; benchmark on real infrastructure.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def prepare_password(
    submitted: str, unicode_rule: str, creating: bool = False
) -> str:
    if not isinstance(submitted, str):
        raise ValueError("Invalid password input type")

    # encode() defaults to strict, rejecting invalid surrogates.
    raw = submitted.encode("utf-8")
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Password input too large")

    if unicode_rule == NEW_UNICODE_RULE:
        effective = unicodedata.normalize("NFC", submitted)
    elif unicode_rule == LEGACY_UNICODE_RULE:
        effective = submitted
    else:
        raise ValueError("Unknown Unicode password policy")

    if len(effective.encode("utf-8")) > MAX_INPUT_BYTES:
        raise ValueError("Normalized password too large")

    # Enforce NEW password standards only at creation; do not lock out
    # legacy users merely because old passwords miss the new policy.
    if creating and len(effective) < MIN_NEW_CODEPOINTS:
        raise ValueError("Password does not meet new policy")
    return effective


def create_password_record(submitted: str) -> dict:
    effective = prepare_password(
        submitted, NEW_UNICODE_RULE, creating=True
    )
    # In production: check denylist before hashing.
    return {
        "algorithm": "argon2id",
        "unicode_rule": NEW_UNICODE_RULE,
        "password_hash": hasher.hash(effective),
        "credential_version": 1,
    }


def verify_password(submitted: str, record: dict) -> bool:
    if record.get("algorithm") != "argon2id":
        return False
    try:
        effective = prepare_password(
            submitted, record["unicode_rule"], creating=False
        )
        return hasher.verify(record["password_hash"], effective)
    except (ValueError, UnicodeError, InvalidHashError, VerificationError):
        return False


composed = "Caf\u00e9-mot-cau-mat-khau-rieng"
decomposed = "Cafe\u0301-mot-cau-mat-khau-rieng"
assert composed != decomposed
assert unicodedata.normalize("NFC", decomposed) == composed

new_record = create_password_record(composed)
assert verify_password(composed, new_record)
assert verify_password(decomposed, new_record)  # Same NFC.

legacy_record = {
    "algorithm": "argon2id",
    "unicode_rule": LEGACY_UNICODE_RULE,
    "password_hash": hasher.hash(composed),
}
assert verify_password(composed, legacy_record)
assert not verify_password(decomposed, legacy_record)
~~~

### What Does the Code Illustrate?

1. **Creation and verification use the same server-chosen policy**.
2. An NFC verifier intentionally treats two canonically equivalent forms as **the same effective password**.
3. A legacy raw verifier distinguishes bytes, accepting only the form used when creating the record.
4. Size limits are checked **before and after** normalization.
5. Every new Argon2id hash receives a library-generated random salt; plaintext is never stored.
6. The Unicode policy is stored **separately from Argon2id PHC metadata**, avoiding guesses based on creation timestamp or hash length.

**Limitations:** This is an educational example lacking a database, rate limits, create/change/reset logic, breached-password checks, MFA, session revocation, KDF parameter validation, or monitoring. Never copy illustrative cost/length settings directly into production.

### Do Not Test Only One Algorithm

If a system uses **bcrypt**, **scrypt**, or **PBKDF2**, the same rule holds: specify the Unicode policy and byte input **before** calling the password KDF. Never apply one rule when creating a bcrypt hash and another when verifying, or derive PBKDF2 from UTF-16 bytes while verifying from UTF-8 bytes.

## 11. Bcrypt-Specific Pitfall: 72 Bytes Is Not 72 Characters

Many historical bcrypt implementations have an input limit of around **72 bytes**, not 72 Unicode code points or 72 UTF-16 code units.

Hypothetical examples:

~~~text
80 ASCII "a" characters   -> 80 UTF-8 bytes
40 NFC "é" characters     -> 80 UTF-8 bytes
40 × ("e" + acute mark)   -> 120 UTF-8 bytes
~~~

Even though users might see the latter two as "40 accented characters," the input bytes differ. If one bcrypt version **truncates at 72 bytes** while another **rejects long inputs**, results will diverge. An older system may have accepted long passwords based solely on their 72-byte prefix, making multiple supposedly distinct secrets equivalent.

**Never slice passwords to 72 bytes** as a "quick fix" to make bcrypt work. For new systems needing long Unicode passphrases, prefer an algorithm and library designed for suitable inputs such as Argon2id. For legacy bcrypt:

- Determine **actual behavior of the old library/version** and encoding rules.
- Verify old credentials exactly as stored.
- Design controlled password change / hash upgrade and new length policies.
- Avoid applying new rules in ways that needlessly lock out users with long legacy passwords.

Avoid ad-hoc pre-hashing formulas before bcrypt; any pre-hashing scheme must be an audited design with explicit metadata that cannot be altered without a compatibility plan.

## 12. Denylists and Unicode Normalization Must Share the Same Contract

During **new-password creation**, systems often screen against **common or breached password** lists before hashing. An easily overlooked issue: denylist data and user passwords can use **different Unicode forms**.

| Situation | Risk |
| --- | --- |
| Denylist checks raw while hash uses NFC | A decomposed password can **slip past** the list yet get saved as the blocked NFC form |
| Denylist auto-lowercases/casefolds while KDF keeps case | Can be a broader blocking policy; must be documented without altering secret before hashing |
| Range lookup runs on raw password while KDF uses NFC | Lookup result does not reflect the **effective secret** being hashed |
| Denylist uses NFKC while KDF uses NFC | May block more choices than expected; needs explanation and false-positive measurement |
| Registration checks denylist, reset skips it | Same account can set a blocked password via another flow |

If policy selects **NFC as KDF input**, breached-password screening should evaluate the **effective post-NFC value**, optionally adding case-insensitive/context-specific rules **solely for acceptance decisions** if policy specifies. Prevent Unicode input in one branch from bypassing the denylist.

**Note:** Checking breached passwords via a SHA-1 prefix or other digest **does not mean storing passwords directly with SHA-1/SHA-256**. The password verifier still requires salted Argon2id/bcrypt/scrypt/PBKDF2 with a work factor. Never send plaintext passwords or user-linked full digests to external services.

## 13. Registration, Login, Change, and Reset Must Go Through One Shared Library

A product typically has multiple paths creating or verifying secrets:

| Endpoint | Rule That Must Hold | Frequent Mistake |
| --- | --- | --- |
| **Register** | Validate new password, apply Unicode policy, denylist, create hash | Frontend uses NFC while server hashes raw; client checks only code points |
| **Login** | Look up credential, fetch record's policy, transform accurately, and verify | Applying current rules to legacy hashes |
| **Change password** | Re-auth, new policy for new password, atomic update | Change form calls `trim()` while registration did not |
| **Forgot/reset password** | Single-use token, new policy, KDF, revoke sessions | Reset page uses different backend / forgets normalization |
| **API/SDK/mobile** | Same Unicode protocol and server policy | Client lowercases or serializes differently |
| **Upgrade/re-hash** | Verify per old policy, transition when authorized | Rehashing wrong input or missing metadata |

Place one authoritative library/function in the **identity backend layer** instead of duplicating normalization code across handlers. Clients can show policy hints, yet **the server must decide**.

### Why Not Normalize Directly at the Proxy?

A proxy receiving a request body typically does not know **which field is a password** and **which rule applies to the stored credential**. If a proxy alters UTF-8, it can corrupt tokens, payload signatures, usernames, or other data. Keep password parsing/validation/normalization inside a context-aware application layer.

## 14. Migration: Never Silently Change Rules for Old Hashes

Suppose a system previously hashed **raw UTF-8**. Starting in a new release, the server wants to normalize with **NFC**. Merely adding:

~~~python
password = unicodedata.normalize("NFC", submitted_password)
~~~

everywhere before verify can cause users who registered in decomposed form to **lose login access**: the old hash reflects old raw bytes, whereas login now computes NFC bytes.

### Controlled Approach

1. **Inventory:** determine which app/backend versions created password hashes, encodings, normalizations, byte caps, and KDF algorithms.
2. **Attach scheme/policy identifiers:** e.g., `raw-utf8-v1` for confirmed legacy records, `nfc-utf8-v2` for new hashes.
3. **Compatible reads:** on login, fetch the policy **from the record** and verify strictly as created. Never try arbitrary variants.
4. **Upgrade upon successful verification:** if policy permits, create a new verifier from the **user-supplied, verified password** under the new policy, then update conditionally (*compare-and-swap*) so another reset is not overwritten.
5. **Evaluate semantic shifts:** moving from raw to NFC can make previously distinct representations equivalent. Document policy, write tests, and design proper UX.
6. **Inactive accounts or unclear historical data:** use a **password reset** flow to establish a fresh secret rather than guessing the old Unicode policy.
7. **Retire legacy on schedule:** remove the old verification branch only when no records/clients need it and recovery channels are ready.

### Do Not Try Every Unicode Variant to "Rescue" Logins

A hotfix may try raw, NFC, NFD, NFKC, and lowercase on every request. That creates problems:

- Broadens the set of inputs accepted as **the same password**, sometimes beyond the original intent.
- Runs multiple KDFs, increasing CPU/RAM usage and the DoS surface.
- Behaves unpredictably when old hashes were truncated or used another pepper/encoding.
- Can introduce timing differences revealing record/policy state and hinders auditing.

If a special compatibility path is unavoidable for unversioned legacy data, **analyze how those records were actually created** and build a tightly scoped, time-boxed branch — never unbounded fallbacks or random normalization guessing.

## 15. Updating Hashes Must Avoid Race Conditions

Even when Unicode verification is right, upgrades can still fail under two concurrent requests:

~~~text
T0: Login reads legacy raw-utf8-v1 verifier, version 7.
T1: User resets password, writes new verifier and bumps version to 8.
T2: Login finishes verifying old password and prepares to rehash as nfc-utf8-v2.
T3: Blind write overwrites the freshly reset password with the old secret.
~~~

Perform a **conditional read-and-update** keyed by credential version. Illustrative PostgreSQL example:

~~~sql
UPDATE password_credentials
SET password_hash = :new_argon2id_hash,
    unicode_rule = 'nfc-utf8-v2',
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND credential_version = :observed_credential_version
  AND unicode_rule = :observed_unicode_rule
  AND password_hash = :observed_password_hash
  AND password_state = 'ACTIVE';
~~~

The application must check the **updated row count**. If it is 0, the credential may have changed or been revoked; do not issue a session based on stale state. In databases with case-insensitive collations, understand exact string-comparison semantics for hashes in SQL; relying on an **atomic version** is essential, and hash equality checks should use exact/binary semantics.

**Upgrading normalization policy does not equal changing a password or remediating a compromised password.** If an attacker already knows the true secret, rehashing the same password with NFC and higher Argon2id cost does not invalidate that secret; you must change/reset the password and review sessions.

## 16. Password Managers, Copy/Paste, and Accented Keyboards

Unicode differences do not come from code alone:

- **Vietnamese keyboards:** input methods may emit precomposed letters or combining marks; users may copy from other documents.
- **Password managers:** usually store the exact generated value. If an app alters input after autofill, it can break login.
- **Copy/paste:** can carry leading/trailing spaces, combining marks, or invisible formatting characters.
- **Active IME composition:** a handler modifying the input mid-composition can corrupt diacritic typing.
- **Emojis and ZWJ:** the same visual idea can be represented by different code point sequences depending on sequence and variation selectors.
- **Browser/native apps:** UI attributes disabling autocorrect/autocapitalize only assist; they do not replace backend validation.

### Designing a Safe Input Experience

1. Allow **paste and autofill**; never block password managers.
2. Avoid `onInput` handlers that automatically `trim()`, `toLowerCase()`, strip diacritics, or sanitize passwords.
3. If a password is rejected, state the general rule; **never log plaintext or password digests**.
4. If the product chooses NFC, document Unicode handling and test across mobile, browsers, CLI, and password managers.
5. Consider a secure show/hide password toggle so users can catch typing mistakes; ensure analytics tools do not capture the value.
6. Never use differing visible character counts as proof of password mismatch; debug using **controlled test vectors**, never reading real customer passwords.

## 17. KDF, Salt, and Byte Input: Unchanging Principles

Unicode policy determines **which string enters the KDF**, without replacing dedicated cryptography:

| Algorithm | Input Requiring Consistent Normalization | Notes |
| --- | --- | --- |
| **Argon2id** | Post-server-policy string/bytes, encoded as library requires | Time/memory work factors; unique random salt |
| **scrypt** | Consistent password bytes at create and verify | Must retain `N, r, p` and record salt |
| **bcrypt** | Consistent input bytes; watch ~72-byte cap of many implementations | Scheme/version and legacy behavior must be managed |
| **PBKDF2-HMAC** | Consistent password bytes, PRF, and iteration count from record | Do not confuse with a single direct SHA-256 call |

KDF output exhibits the avalanche effect: identical-looking passwords with different bytes yield different verification outcomes. Having **different salts** across records is right and necessary; during verification, the library uses the **stored salt**, never generating a new random salt.

**Unicode normalization neither encrypts nor decrypts passwords.** A password verifier cannot be "decrypted back" to fix old records. You can only verify user-supplied input under a known policy or require a secret reset.

### Peppers (If Used) Must Follow the Same Pipeline

When a system uses a pepper — a server secret managed outside the DB — explicitly define the order:

~~~text
Unicode input
  -> approved normalize/version rule
  -> UTF-8 encoding
  -> vetted pepper/HMAC transform, if any
  -> password KDF with appropriate salt/work factor
  -> verifier and metadata
~~~

Changing the order of normalization or pepper breaks verification of old verifiers. Never use a pepper to replace salts or reduce cost, and never commit peppers to logs or repositories.

## 18. Logging and Privacy When Debugging Unicode

A Unicode login bug may tempt developers to log full passwords or hex bytes "for comparison." **Never do this in production**: both plaintext and byte representations of a password are **secrets usable to take over accounts**.

Minimal information that may be logged per policy:

| Consider Logging | Never Log |
| --- | --- |
| Policy identifier, version, algorithm family/cost tier | Plaintext password or normalized password |
| Error codes `invalid_utf8`, `input_too_large`, `verification_failed` | Password bytes in hex/base64 |
| Client/browser/app version as needed | Password hash, pepper, reset token, access token |
| Aggregate KDF latency and library error counts | User-linked SHA-1/SHA-256 password digests |
| Non-user-linked synthetic test vectors | Full request body containing password fields |

To analyze a specific bug, create a **test account and synthetic password**, reproduce across clients, and inspect code points and bytes of the **test data**. Never collect real secrets or forward them into support tools.

### Watch Account Enumeration

Never return different errors based on whether an account exists or uses a legacy policy. A request with malformed Unicode may be rejected syntactically before lookup; **invalid credential** cases should share a generic response. Timing differences between raw/NFC/historical-cost verifications should be evaluated alongside pre-KDF rate limits and load controls.

## 19. Client/Server Test Matrix

Test using **synthetic passwords controlled by QA**, never real user passwords. Test both bytes and end-to-end authentication flows.

| Case | Test to Run | Expected Result |
| --- | --- | --- |
| Precomposed `é` and `e + ◌́` | Register on web, log in on mobile/CLI | Per shared policy: NFC treats as equivalent; raw distinguishes |
| Composed Vietnamese diacritics | Compare NFC before and after serialization | No lost accents, no faulty double normalization |
| Fullwidth `ＡＢＣ` vs. `ABC` | Distinguish NFC and NFKC | Not auto-merged if policy is NFC only |
| Emoji `🔐` | Compare JS `.length`, Python `len`, and UTF-8 bytes | Units never treated as interchangeable |
| ZWJ emoji `👩‍💻` | Grapheme/codepoint/UTF-16/byte | Displayed length limits clearly defined |
| Leading/trailing spaces | Submit/copy/paste, form reset | Never silently trimmed |
| Upper/lower case | Web/mobile/CLI | Never lowercased unless intentional special policy |
| NUL/control/zero-width code points | API validation and password managers | Handled per policy; no inconsistent hidden filters |
| Unpaired surrogate from JS string | Strict serialization and decoding | Does not create colliding secrets via silent replacement |
| Input exceeding raw byte cap | Before KDF/DB | Controlled rejection, no truncation |
| Input exceeding post-normalization cap | After normalize | Controlled rejection, no bypass |
| Legacy bcrypt above 72 bytes | Real library/version and migration | Exact behavior known, no manual slicing |
| Register uses NFC, login uses raw | Cross-client integration | Test catches policy mismatch |
| Legacy raw record with NFD | Verify via legacy metadata | Does not apply new NFC and lock out account |
| Rehash concurrent with reset | Credential version/CAS | Never overwrites newer password with stale result |
| Denylist and KDF share NFC policy | Check canonical input | NFD representation cannot bypass denylist |
| Reset token and session revocation | Change/reset from different clients | Enforces state properly, does not leak account |
| Backend revision skew | Canary, rollback, multi-node | Detects drift and still verifies issued formats |

### Server–Client Test Vectors

A test suite can define:

~~~text
ID: unicode-nfc-01
raw_input_codepoints: U+0043 U+0061 U+0066 U+0065 U+0301
policy: nfc-utf8-v2
expected_effective_codepoints: U+0043 U+0061 U+0066 U+00E9
expected_effective_utf8_hex: 43 61 66 C3 A9

ID: unicode-raw-02
raw_input_codepoints: U+0043 U+0061 U+0066 U+0065 U+0301
policy: raw-utf8-v1
expected_effective_utf8_hex: 43 61 66 65 CC 81
~~~

**The vectors above are synthetic test passwords**. Never build production telemetry by recording bytes of real passwords.

## 20. Automated Cross-Language Contract Testing

Instead of trusting that JavaScript and Python always handle Unicode identically across versions, verify an approved vector set on both sides.

Python example checking normalization and bytes:

~~~python
import unicodedata

vectors = [
    ("Caf\u00e9", "43 61 66 C3 A9"),
    ("Cafe\u0301", "43 61 66 C3 A9"),
    ("🔐", "F0 9F 94 90"),
]

for raw, expected_hex in vectors:
    effective = unicodedata.normalize("NFC", raw)
    actual = " ".join(
        f"{b:02X}" for b in effective.encode("utf-8")
    )
    assert actual == expected_hex
~~~

When writing JavaScript tests, use `TextEncoder().encode(raw.normalize("NFC"))` and compare against the **same expected hex** of each vector. In end-to-end tests, send test passwords over the **actual JSON/form/native protocol** rather than merely comparing local helper outputs.

### Unicode Version Issues

Runtimes/libraries may rely on **different Unicode versions**, causing newer characters or edge cases to yield different results over time. Systems should:

- Identify and test **supported runtimes**.
- Track policy versions and deploy synchronously.
- Test on realistic character sets users may enter, including Vietnamese diacritics and emojis.
- Assess compatibility when upgrading Python, Node, ICU, Java, mobile libraries, or changing Unicode normalization behavior.

Never hand-code NFC rules using manual string-replacement tables. Use reliable Unicode libraries and test vector suites.

## 21. Common Mistakes

**"If two strings look identical, the KDF must give the same result."** False. The KDF operates on the actual input string/bytes, not on how a font renders glyphs.

**"JavaScript `.length` and Python `len()` are the same."** False for many non-BMP characters; JS counts UTF-16 code units while Python `len(str)` counts code points.

**"One emoji is always one code point."** False. Composite emojis can consist of many code points and ZWJ.

**"Enabling NFC on the client solves everything."** False. Clients are not authoritative, can be bypassed, and do not solve legacy hashes or other endpoints.

**"Every password must be normalized with NFKC to be stronger."** No. NFKC can merge more distinct secrets; it is a policy choice with trade-offs and does not increase entropy.

**"If you can lowercase emails, you can lowercase passwords too."** False. Emails are identifiers needing separate canonicalization; passwords are secrets requiring explicit rules.

**"Trimming spaces doesn't matter."** False. Spaces can be a valid part of a passphrase.

**"Bcrypt's length of 72 means 72 Unicode characters."** False in many implementations; it is a historical **byte** limit.

**"All raw hashes can be converted to NFC with SQL."** False. Hashes are not plaintext and cannot be validly converted without the password or a reset flow.

**"For legacy logins, just try raw, NFC, NFKC, and lowercase to be safe."** Dangerous. It alters the accepted password set, multiplies KDF calls, and muddles compatibility.

**"An Argon2id PHC string automatically records the app's Unicode normalization rule."** No. PHC stores KDF metadata, not application-layer Unicode preprocessing policy by default.

**"We can log password bytes in hex to debug because it's just hex."** No. Hex of password bytes is still the recoverable password.

**"If you normalize, you don't need salts or work factors."** False. Normalization only handles string representation; password storage still requires a dedicated password KDF with proper salt and cost.

## 22. Client/Server Differences Implementation Checklist

- [ ] Clearly define the Unicode password policy: raw UTF-8, NFC, or another form, with rationale and version.
- [ ] Enforce the policy on the **server**, not solely in JavaScript/mobile UI.
- [ ] Use the exact same rule for creation and verification of a record, covering registration, login, change, and reset.
- [ ] Store `unicode_rule` or an identifier sufficient to verify legacy hashes under their creation-time policy.
- [ ] Separate email/username canonicalization from password handling; never reuse trim/lowercase helpers.
- [ ] Never silently alter, truncate, strip accents, trim, or casefold passwords outside intentional policy.
- [ ] Distinguish graphemes, code points, UTF-16 code units, and UTF-8 bytes when checking length.
- [ ] Validate input size before and after normalization to prevent DoS.
- [ ] Use valid/consistent UTF-8 decoding; never silently substitute bad bytes with replacement characters.
- [ ] Test precomposed/decomposed Vietnamese data, combining marks, emojis, ZWJ, and compatibility characters.
- [ ] Test identical vectors across browser, mobile, CLI, and backend on supported runtimes.
- [ ] Never manually truncate bcrypt at 72 bytes; document legacy behavior before migrating.
- [ ] Check denylists against the same effective secret the KDF will process, optionally with broader approved blocking rules.
- [ ] Generate hashes using Argon2id/scrypt/bcrypt/PBKDF2 with unique salts and benchmarked work factors; never store direct `SHA-256(password)`.
- [ ] Never treat client-side password validators as the sole control; server explicitly rejects invalid requests.
- [ ] For migrations, verify under the old policy first, rehash/reset intentionally, and use CAS to avoid races.
- [ ] On password change/reset, handle session revocation, MFA, and recovery tokens per policy.
- [ ] Never log plaintext, normalized passwords, password bytes, hashes, or peppers when debugging.
- [ ] Test rollout/rollback across nodes and check for policy/config drift.

## 23. Self-Check Questions

1. **Do `"é"` and `"e + U+0301"` always have identical UTF-8 bytes?** No. They can render identically yet differ in bytes unless the same normalization is applied.
2. **Why does JS `.length` differ from Python `len()` for emoji `🔐`?** JavaScript counts 2 UTF-16 code units, while Python typically counts 1 code point.
3. **How do NFC and NFKC differ?** NFC handles canonical equivalence; NFKC also collapses compatibility equivalents such as fullwidth characters.
4. **Does the client have authority to decide final Unicode policy?** No. The server must enforce an authoritative policy consistently.
5. **If signup uses NFC while login uses raw, what is the risk?** Decomposed/precomposed strings may fail to match depending on the client, causing login failures.
6. **Why shouldn't passwords be `trim()`med automatically?** Because spaces may be part of the secret and trimming alters the input.
7. **Can 72 characters serve as a safe threshold for bcrypt?** No. Many bcrypt implementations are limited to 72 **bytes**.
8. **Does Argon2id's PHC string automatically record the app's NFC/NFD rule?** No; separate policy metadata is needed when the system has differing preprocessing rules.
9. **Why not normalize old hashes directly in the DB?** Hashes are not plaintext passwords and cannot be reversed to re-normalize.
10. **If a password verified under legacy raw, what is needed to upgrade to NFC?** Intentional policy approval, generating a new verifier from the valid password the user just entered, conditional updating, or requiring a reset when appropriate.
11. **Should the denylist check raw input if the KDF uses NFC?** It should not check raw alone; evaluate the effective policy-processed value to prevent bypasses.
12. **Why not log password bytes in hex for debugging?** Because hex is a representation reversible back to the password.
13. **Does Unicode normalization defend against offline hash guessing?** It does not replace a KDF: salts, costs, and a dedicated password hashing algorithm are still required.

**Remember:** **Client and server differences in Unicode handling** can turn two identical-looking passwords into **two different byte sequences**, or silently merge multiple secrets into one if clients arbitrarily normalize/trim/lowercase. Define a **versioned Unicode rule on the server**, apply it consistently at creation and verification, distinguish bytes from displayed characters, test across browsers/mobile/backend, and preserve compatibility with legacy hashes. Beyond the Unicode step, passwords must still be protected by **Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate salts and work factors**, alongside denylists, rate limits, and secure session management.
