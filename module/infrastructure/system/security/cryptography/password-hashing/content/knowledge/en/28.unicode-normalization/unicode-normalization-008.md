# Do Not Alter Passwords Unintentionally: Unicode, Normalization, and Password Hash Consistency

A user may type **the exact same password as they perceive it** on registration and login screens, yet the system receives **different byte sequences**. Causes include Unicode offering multiple representations for visually identical characters, browsers or apps altering input automatically, and rules like `trim`, `toLowerCase`, and `normalize` being applied inconsistently.

For password hashing, this affects both security and availability. Argon2id, bcrypt, scrypt, and PBKDF2 all accept **bytes or a deterministic byte representation**. If input bytes change, the derived password hash changes; users get locked out of their accounts, the system may create unintended verification variants, or attackers may exploit poorly implemented compatibility paths.

**"Do not alter passwords unintentionally"** means a system must have an explicit policy converting user-entered strings into bytes for the password KDF, **without arbitrarily trimming spaces, changing case, substituting characters, or changing normalization across registration, login, password change, and password reset**. When Unicode normalization is part of policy, it must be defined, tested, and versioned; the behavior of existing password records must never be changed silently.

This lesson belongs to the **Unicode and Normalization** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's overall goal is storing/verifying passwords resiliently against offline guessing, distinguishing one-way password hashes from standard encryption, choosing salts and work factors for Argon2id, bcrypt, scrypt, and PBKDF2, as well as upgrading hashes and protecting the login flow. This lesson focuses on **password integrity when converting from Unicode string to bytes**, connecting that to hashing, verification, migration, and practical testing.

## 1. Password Hashing Processes Bytes, Not Visual Character Shapes

Users see rendered text on screen. Computers process a sequence of **Unicode character codes** (*code points*) and encode them into bytes, typically using **UTF-8**.

A conceptual model:

~~~text
User types into password field
          |
          v
Application's Unicode string
          |
          v
Published password-handling policy:
  - preserve string per chosen rule, or
  - intentional, consistent Unicode normalization
          |
          v
Encode to bytes per versioned policy, e.g., UTF-8
          |
          v
Argon2id / bcrypt / scrypt / PBKDF2-HMAC
          |
          v
Password hash stored with salt, cost, and metadata
~~~

The derivation `KDF(passwordBytes, salt, parameters)` is deterministic by design: **identical input bytes, identical salt, identical parameters, and optional secret combination produce the same output**. Conversely, if **`passwordBytes` differs**, the output nearly always differs; there is no "check if two strings look alike" inside the KDF.

At login, the system must replay **the exact byte policy applied when the hash was created** before calling the verify API. A stored password hash does not contain plaintext for the app to "decrypt and fix" later when policies evolve.

## 2. Lookalike Characters Can Have Different Unicode Representations

A classic example is the letter **é**:

| Representation | Code Point Sequence | UTF-8 in Hex | Visual Result |
|---|---|---|---|
| Precomposed character form | `U+00E9` | `C3 A9` | é |
| Base letter + combining mark form | `U+0065 U+0301` | `65 CC 81` | é |

Both forms can be drawn **nearly or completely identically** on screen, yet their code point and byte sequences differ. In a password:

~~~text
Password A: caf\u00E9
Code points:  U+0063 U+0061 U+0066 U+00E9
UTF-8 bytes:  63 61 66 C3 A9       (5 bytes)

Password B: cafe\u0301
Code points:  U+0063 U+0061 U+0066 U+0065 U+0301
UTF-8 bytes:  63 61 66 65 CC 81    (6 bytes)
~~~

In the block above, `\u00E9` and `\u0301` are written in escape notation for easy inspection at the code point level. If an application stores a hash from **Password A** and verifies with bytes from **Password B** without a shared normalization policy, the user may receive "incorrect password."

### Three Length Units That Cannot Be Equated

- **Grapheme cluster:** character cluster a user perceives as one displayed character, potentially consisting of multiple code points.
- **Unicode code point:** `U+...` value representing one Unicode unit; one visible character can contain several code points.
- **UTF-8 byte:** actual unit processed by the password KDF or library after encoding; one code point typically uses one to four bytes in UTF-8.

In JavaScript, `string.length` counts **UTF-16 code units**, not UTF-8 bytes and not guaranteed to equal grapheme clusters. For instance, a common emoji typically occupies two UTF-16 code units yet four UTF-8 bytes. For passwords, **byte limits matter especially with bcrypt**, while UX needs to consider character clusters or display.

## 3. What Are NFC, NFD, NFKC, and NFKD?

Unicode defines normalization forms to map equivalent strings under Unicode rules into standardized representations.

| Form | Core Idea | Common Effect | Point of Caution |
|---|---|---|---|
| **NFC** | Canonical decomposition then recomposition where possible | `e + ◌́` becomes `é` when a matching precomposed form exists | Still alters input bytes relative to raw string |
| **NFD** | Canonical decomposition | `é` becomes `e + ◌́` | Can increase code points/bytes depending on string |
| **NFKC** | Compatibility decomposition then composition | Maps many presentation/compatibility characters to one form | **Can merge characters differing visually or semantically** |
| **NFKD** | Compatibility decomposition | Expands certain presentation characters into component sequences | Can also markedly alter the set of distinguished values |

Example of **canonical equivalence**:

~~~javascript
const composed = 'caf\u00E9';
const decomposed = 'cafe\u0301';

console.assert(composed !== decomposed);
console.assert(composed.normalize('NFC') === decomposed.normalize('NFC'));
console.assert(composed.normalize('NFD') === decomposed.normalize('NFD'));
~~~

Example of **compatibility equivalence**:

~~~javascript
console.assert('\u2460'.normalize('NFKC') === '1'); // ① -> 1
console.assert('\uFF21'.normalize('NFKC') === 'A'); // Ａ -> A
~~~

These examples show that **NFKC can turn two strings the user intentionally distinguished into the exact same cryptographic input**. This is not a *cryptographic hash collision*: normalization mapped two inputs to the same string **before hashing**. That distinction matters when evaluating password policy, not just optimizing display UX.

**Normalization does not mean `trim`, `toLowerCase`, or character filtering.** Choosing NFC does not make passwords case-insensitive, remove leading/trailing spaces, or "fix" visually similar characters from different alphabets.

## 4. Policy Decision: Preserve Raw Unicode or Normalize?

Multiple designs are valid depending on applicable standards, system history, and product requirements. Never claim a single option is right for every deployment.

### Option A — Preserve String Under an Explicit Byte Rule

~~~text
passwordBytes = UTF8(rawPassword)
~~~

**Pros:** preserves distinctions between different inputs; never merges characters via compatibility mappings. **Trade-off:** users can see two identical passwords that lack identical bytes due to input methods or Unicode composition differences. Requires guidance and cross-platform testing.

### Option B — Intentional Canonical Normalization, e.g., NFC

~~~text
passwordBytes = UTF8(NFC(rawPassword))
~~~

**Pros:** *canonically equivalent* forms yield identical bytes before the KDF. **Trade-off:** initial byte differences are unified; this change must apply consistently with a plan for existing hashes.

### Option C — Compatibility Normalization, e.g., NFKC

~~~text
passwordBytes = UTF8(NFKC(rawPassword))
~~~

**Pros:** can improve compatibility across certain input/presentation forms and align with specific secret-processing standards. **Trade-off:** more distinct characters collapse together; alters the **accepted password set** more sharply than NFC. Must be grounded in standard requirements / product evaluation, thorough testing, and a versioning plan.

An organization should reference the **current authentication standard applicable to its product** when selecting normalization, rather than treating a blog snippet as mandatory law. What matters in this lesson is **not altering the chosen rule accidentally**.

### Decision Table

| Question | Must Be Documented as Policy |
|---|---|
| Normalize or not? | Raw UTF-8, NFC, NFKC, or another evaluated rule |
| Where to normalize? | Authoritative backend, applied uniformly across all credential creation/verification paths |
| Which byte encoding? | UTF-8 or explicitly versioned legacy encoding |
| What input limits? | Pre- and post-normalization bytes, maximum length, invalid Unicode handling |
| When applied? | Registration, login, password change, reset, rehash, password-related recovery |
| How are old hashes handled? | Explicit versioning and migration process; never infer policy from digest |
| Strip whitespace, lowercase, or alter characters? | **Not automatically by default**; any rule must be an intentional change and reviewed separately |
| Who tests? | Security, backend, client/mobile, QA, operations, and accessibility owners |

**Foundational rule:** never let a UI library or shared helper accidentally dictate password policy unbeknownst to the backend.

## 5. Unintended Transformations That Frequently Cause Bugs

| Operation | Common Situation | Impact on Passwords |
|---|---|---|
| `trim()` or `strip()` | Reusing a form's "input cleanup" helper | Drops leading/trailing whitespace intentionally entered by the user |
| `toLowerCase()` | Sharing email/username normalization logic | Makes passwords unexpectedly case-insensitive |
| `toUpperCase()` | Normalizing identifiers or text inputs | Changes password bytes and can merge distinct values |
| `normalize('NFKC')` without policy | Used globally to "fix Unicode" | Can merge values that were previously distinct |
| Stripping Vietnamese diacritics or combining marks | Reusing accent-free search helpers | Turns password into a different string, reducing distinguishability |
| Stripping all invisible characters | Generic text-filtering rule | Can break ZWJ emojis or passwords containing valid format chars |
| Collapsing multiple spaces into one | Search optimization or text cleanup logic | Password `"a  b"` becomes `"a b"` |
| Auto-converting straight quotes to curly quotes | Smart keyboards / text replacement | Changes code points despite similar appearance |
| Autocorrect, auto-capitalization | Mobile keyboards or misconfigured input fields | User may not notice the submitted string changed |
| Slicing string by **displayed characters** | UI and backend use different units | Can slice mid-Unicode sequence or prematurely before required bytes |
| Environment-dependent default charset | Old server used Latin-1, new server uses UTF-8 | Registration and verification hashes become incompatible |
| Handling JSON/URL as plain text | Broken form encoding or double-decoding | Characters `+`, `%`, spaces can change |
| Inserting newlines on copy/paste | Copying from documents/password managers | May inject `CR`/`LF`, which another layer then strips |

Most of these operations make sense for **identifiers, search, or display text**, yet are **inappropriate by default for authentication secrets**. Never share one `normalizeUserInput()` function across email, username, promo codes, and passwords.

### Whitespace Is Part of the Password When Policy Permits

Example:

~~~text
Password A = "  mot cum mat khau  "
Password B = "mot cum mat khau"
~~~

These two strings differ. If registration calls `trim` while login does not, the user cannot verify. If both call `trim`, the application unintentionally treats distinct secrets as the same password. **Never alter passwords to "help the user" unless it is part of a designed, clearly communicated rule.**

### Case Sensitivity

Passwords `Password42` and `password42` should normally be treated as two different strings under a case-sensitive policy. Never cite "emails are case-insensitive" to lowercase entire request payloads. With Unicode, case mapping is also more complex than ASCII and can alter string length.

## 6. Grapheme Clusters, Code Points, UTF-16, and UTF-8

To design length limits accurately, know which unit each component actually uses:

| Measurement | What Does It Measure? | What Is It Used For? |
|---|---|---|
| Grapheme cluster | Character cluster perceived by user as one unit | UX, rendering, and user feedback |
| Unicode code point | Number of code points in the string | One form of application character counting |
| UTF-16 code unit | `length` unit of JavaScript strings | Limits/checks in certain APIs and DOM |
| UTF-8 byte | Actual data passed to the KDF after encoding | Bcrypt/KDF library limits, request size, and safe handling |

JavaScript example:

~~~javascript
const text = '🔐';

console.assert(text.length === 2);                 // UTF-16 code units
console.assert([...text].length === 1);            // Code points
console.assert(Buffer.byteLength(text, 'utf8') === 4); // UTF-8 bytes
~~~

With sequences combining multiple code points into **one grapheme cluster**, even `[...text].length` does not match user-perceived characters. Setting `input.maxLength = 72` in the UI neither guarantees at most 72 UTF-8 bytes nor protects bcrypt from processing inputs exceeding its byte limit.

### Never Silently Truncate Characters

A system with an internal input-byte cap may **reject inputs over the limit with a clear message**, yet should never silently truncate the password and hash the prefix unknowingly. Truncation can cause two passwords differing at the tail **to be treated as identical**.

For many traditional bcrypt libraries, only the **first 72 input bytes** are processed. With 18 `🔐` emojis, UTF-8 consumes \(18 \times 4 = 72\) bytes; any trailing character falls **completely outside what bcrypt processes** if the library silently truncates.

~~~javascript
const first72Bytes = '🔐'.repeat(18);
const a = first72Bytes + 'A';
const b = first72Bytes + 'B';

console.assert(Buffer.byteLength(first72Bytes, 'utf8') === 72);
console.assert(Buffer.byteLength(a, 'utf8') === 73);
console.assert(Buffer.byteLength(b, 'utf8') === 73);
~~~

**In bcrypt implementations that truncate at 72 bytes**, `a` and `b` can be treated identically because the difference lies past the inspected portion. You cannot fix this by comparing two hashes after the library already truncated; handle it according to actual policy and library behavior. When supporting long Unicode passwords, prefer a suitable KDF and clear input bounds; for legacy bcrypt, maintain a safe compatibility plan.

## 7. Password Processing Architecture from Client to Password KDF

The backend must be the **authoritative policy enforcer**. The frontend can guide users, yet must never be the sole layer enforcing normalization or byte caps.

~~~mermaid
flowchart TD
    A["User types or pastes password"] --> B["Client preserves data, no arbitrary trim/casefold"]
    B --> C["Transmit over TLS, size-limited request"]
    C --> D["Server determines intent: create new or verify"]
    D --> E{"Create new credential?"}
    E -->|Yes| F["Current byte/normalization policy"]
    E -->|No| G["Byte/normalization policy from stored record"]
    F --> H["Validate bytes/Unicode, UTF-8 encode per policy"]
    G --> H
    H --> I{"Create hash or verify?"}
    I -->|Create| J["KDF.hash: fresh CSPRNG salt + current cost"]
    I -->|Verify| K["KDF.verify: stored salt/cost"]
    J --> L["Store hash and encodingPolicyId"]
    K --> M["Match/mismatch result; check MFA and session"]
~~~

### Avoid Processing Twice

If the frontend called `normalize('NFC')` and the backend calls `normalize('NFKC')`, there is no longer a single policy. If the frontend trims while the backend does not, the hash is computed over a string **already truncated before the server ever saw it**.

It is far better when:

- The frontend **does not modify passwords**, unless a step belongs to an explicitly justified and visible policy.
- The backend enforces a shared rule across **all password-related endpoints**.
- Credential records store `passwordEncodingPolicyId` or equivalent metadata to verify old records accurately.
- Clients are not permitted to send `normalization=NFC` and pick the verification algorithm. The server determines it from trusted policy and credentials.

### Effects of Browsers, IMEs, and Keyboards

On mobile devices, keyboards and autocorrect features can replace characters without users noticing. Password fields should avoid inappropriate autocorrect/autocapitalize, support paste/autofill/password managers, and allow users to inspect their password under private conditions when needed.

With an **IME** (Input Method Editor), avoid submitting forms or running mutating validation mid-composition. Altering a password before composition finishes can hash an incomplete string.

**UX alone does not replace backend policy.** A `type=password` field only masks display; it does not ensure the string reaching the server is stable or processed like all other endpoints.

## 8. JavaScript Example: Verifying Bytes and Normalization

The snippet below runs in Node.js to observe Unicode string behavior. Use **illustrative strings only**, never logging real user passwords.

~~~javascript
import assert from 'node:assert/strict';

const composed = 'caf\u00E9';
const decomposed = 'cafe\u0301';

assert.notEqual(composed, decomposed);
assert.notDeepEqual(
  Buffer.from(composed, 'utf8'),
  Buffer.from(decomposed, 'utf8'),
);

assert.equal(composed.normalize('NFC'), decomposed.normalize('NFC'));
assert.deepEqual(
  Buffer.from(composed.normalize('NFC'), 'utf8'),
  Buffer.from(decomposed.normalize('NFC'), 'utf8'),
);

assert.equal(Buffer.byteLength(composed, 'utf8'), 5);
assert.equal(Buffer.byteLength(decomposed, 'utf8'), 6);

assert.equal('\uFF21'.normalize('NFKC'), 'A');
assert.notEqual('\uFF21', 'A');

const withSpaces = '  long passphrase  ';
assert.notEqual(withSpaces, withSpaces.trim());
~~~

When building such tests, what you verify is the **data-processing contract**: registration and verification must map inputs to bytes identically under the recorded policy version. Do not merely check that the UI shows the same number of dots.

### Detecting Invalid UTF-16 Strings

A JavaScript string can contain an **unpaired surrogate**, which is not a valid Unicode scalar value sequence. Some UTF-8 encoding APIs replace it with `U+FFFD`. If a system does that silently, distinct invalid inputs collapse into identical bytes.

For applications requiring deterministic byte policies, **reject invalid Unicode data** rather than silently substituting. Example check in JavaScript:

~~~javascript
function assertWellFormedUtf16(value) {
  for (let i = 0; i < value.length; i++) {
    const current = value.charCodeAt(i);
    if (current >= 0xD800 && current <= 0xDBFF) {
      if (i + 1 >= value.length) {
        throw new Error('Invalid Unicode input');
      }
      const next = value.charCodeAt(++i);
      if (next < 0xDC00 || next > 0xDFFF) {
        throw new Error('Invalid Unicode input');
      }
    } else if (current >= 0xDC00 && current <= 0xDFFF) {
      throw new Error('Invalid Unicode input');
    }
  }
}
~~~

This is an illustrative check for JavaScript UTF-16 strings. Frameworks receiving HTTP bytes must define **malformed UTF-8 decoding** at the transport/parser boundary before content becomes a string; never assume all runtimes behave identically.

## 9. Example Versioned Policy Using Argon2id

The Node.js example below illustrates two generations of password handling:

- `utf8_raw_v0`: legacy system UTF-8 encoding **without normalization**.
- `utf8_nfc_v1`: new system NFC-normalizing then UTF-8 encoding.

Version names are illustrative, not a global standard. Stored records must bind to **a policy that actually exists** in code.

~~~javascript
import argon2 from 'argon2';

const MAX_PASSWORD_BYTES = 4096; // Illustrative resource limit.
const CURRENT_POLICY_ID = 'utf8_nfc_v1';
const ARGON2_POLICY = {
  type: argon2.argon2id,
  memoryCost: 65_536,
  timeCost: 3,
  parallelism: 1,
};

function assertWellFormedUtf16(value) {
  for (let i = 0; i < value.length; i++) {
    const ch = value.charCodeAt(i);
    if (ch >= 0xD800 && ch <= 0xDBFF) {
      if (i + 1 >= value.length) throw new Error('Invalid Unicode input');
      const low = value.charCodeAt(++i);
      if (low < 0xDC00 || low > 0xDFFF) {
        throw new Error('Invalid Unicode input');
      }
    } else if (ch >= 0xDC00 && ch <= 0xDFFF) {
      throw new Error('Invalid Unicode input');
    }
  }
}

function passwordBytes(input, policyId) {
  if (typeof input !== 'string') throw new TypeError('Password must be a string');
  assertWellFormedUtf16(input);

  // Block huge sizes even before normalization.
  if (Buffer.byteLength(input, 'utf8') > MAX_PASSWORD_BYTES) {
    throw new Error('Password input exceeds supported size');
  }

  let prepared;
  switch (policyId) {
    case 'utf8_raw_v0':
      prepared = input;
      break;
    case 'utf8_nfc_v1':
      prepared = input.normalize('NFC');
      break;
    default:
      throw new Error('Unsupported stored password encoding policy');
  }

  const bytes = Buffer.from(prepared, 'utf8');
  if (bytes.length > MAX_PASSWORD_BYTES) {
    throw new Error('Prepared password exceeds supported size');
  }
  return bytes;
}

export async function createPasswordCredential(newPassword) {
  const bytes = passwordBytes(newPassword, CURRENT_POLICY_ID);
  // Library generates a fresh random salt for Argon2id.
  const hash = await argon2.hash(bytes, ARGON2_POLICY);
  return { passwordHash: hash, encodingPolicyId: CURRENT_POLICY_ID };
}

export async function verifyPasswordCredential(candidate, credential) {
  // encodingPolicyId must come from trusted record/server policy.
  const bytes = passwordBytes(candidate, credential.encodingPolicyId);
  // Library reads m/t/p and salt from the stored Argon2id string.
  return argon2.verify(credential.passwordHash, bytes);
}
~~~

This is an **educational example**, not a production endpoint. It omits gateway request size limits, legacy KDF allowlist dispatch, recent authentication, MFA, Argon2id concurrency caps, DB error handling, and CAS updates. `4096 bytes` and Argon2id parameters in the code are examples only, **not mandatory numbers for every system**. Verify that the library supports `Buffer` inputs and check encoding behavior in the exact version deployed.

**Scope limits:** `passwordBytes` **does not trim**, **does not lowercase**, does not strip invisible characters, and does not strip Vietnamese diacritics. The sole difference between the two versions is the Unicode NFC policy. Callers must always supply the right version; never use `CURRENT_POLICY_ID` to verify legacy hashes.

### When to Call Hash and When to Call Verify?

~~~text
CREATE / CHANGE / RESET PASSWORD:
  bytes = passwordBytes(input, CURRENT_POLICY_ID)
  passwordHash = KDF.hash(bytes)      # Fresh CSPRNG salt
  store { passwordHash, encodingPolicyId }

LOGIN / VERIFY CURRENT PASSWORD:
  record = readCredential(accountId)
  bytes = passwordBytes(input, record.encodingPolicyId)
  matched = KDF.verify(record.passwordHash, bytes)
  # Never generate a new salt or alter rules by intuition.
~~~

Never call `KDF.hash(candidate)` with a new salt and compare strings against `storedHash`; **two hashes with different salts differ even when the password matches**.

## 10. Redesigning Policy Without Breaking Logins

Suppose an application stored millions of hashes with **raw UTF-8**, and later wants to adopt NFC for cross-platform input needs. Switching all verification code to NFC at once can break passwords containing character-composition differences.

### Wrong Way: Changing One Shared Helper Everywhere

~~~text
Before:
  stored = KDF(UTF8(rawPassword), oldSalt, oldCost)

After deploy:
  verify = KDF(UTF8(NFC(submittedPassword)), oldSalt, oldCost)
~~~

If an old record was created from **NFD** while new verification always applies NFC, a visually identical password — or even one entered identically in NFD — may fail to match.

### Right Way: Verify by Record Version

1. **Document exact legacy behavior**, including unintended past trimming, lowercasing, encodings, or bcrypt truncation.
2. **Attach version/metadata** to records whose provenance and handling rules are known with certainty; if unclear, classify them for dedicated handling.
3. On login, **verify under the policy that created the hash**. Never run unbounded normalizations and charsets to guess a password.
4. After valid verification and completing MFA/policy requirements, **evaluate transitioning to the new policy**. If the transition alters the accepted string set, you may require user confirmation or setting a new password to avoid changing secret semantics unintentionally.
5. Create the new hash with a **fresh salt and current work factor**, record the new encoding policy, and update the credential conditionally via version/CAS.
6. If the user no longer knows the password or legacy cannot be verified safely, use a **password reset path with appropriate recovery proof**.
7. Monitor login failures post-deployment **without logging passwords**, keeping rollback/feature flags only for parts that do not weaken authentication.

### Silent Transitions Can Widen Accepted Values

After rehashing from `raw_v0` to `nfc_v1`, two canonically equivalent strings that previously differed in bytes become mutually accepted. That is a **change in authentication behavior**, even though the password typed during migration stayed the same. Under NFKC, the merged string set widens further.

Hence never migrate a policy automatically merely because code returns `verify == true`. Whether to permit new equivalences or require a password change must be evaluated against sensitivity and UX. If you only want to raise KDF cost while keeping password semantics untouched, **rehash under the same old encoding policy** first and migrate Unicode policy in a separate controlled phase.

### Never "Decrypt" a Hash to Fix Unicode

One-way password hashes cannot be decrypted back to plaintext. Given only an old database:

~~~text
storedHash = Argon2id(UTF8(rawPassword), saltOld, paramsOld)
~~~

the application **cannot turn** it into `Argon2id(UTF8(NFC(rawPassword)), saltNew, paramsNew)` without knowing the valid input password. Hashing `storedHash` again and calling it the new password breaks the protocol and fails to remove exposure if the old hash leaked.

## 11. Do Not Arbitrarily Try Multiple Password Variants

A common "quick fix":

~~~text
try verify(rawPassword)
if false: try verify(trim(rawPassword))
if false: try verify(lowercase(rawPassword))
if false: try verify(NFC(rawPassword))
if false: try verify(NFKC(rawPassword))
...
~~~

This approach is dangerous because it:

- Can **expand the valid password set** beyond what the user set.
- Executes extra expensive KDFs, raising DoS risks and timing differences.
- Leaves the system unsure which policy actually succeeded.
- Can accidentally accept a password altered in a way the user never intended.
- Complicates rehashing, auditing, and incident response after hash leaks.

If supporting legacy encodings is unavoidable, use **explicit metadata and an approved variant list scoped to exact record groups**, prioritizing migration upon valid authentication. Never let client requests specify a fallback chain or run every transform in shared libraries.

### Distinguish Policy Migration from Typo Guessing

Never guess "the user probably wanted Vietnamese diacritics stripped" when verification fails. Password managers store the exact generated bytes. Offer clear recovery flows instead of turning distinct passwords into the same secret without the user's knowledge.

## 12. Hard-to-See Characters and Confusables

Unicode contains non-printing characters, formatting controls, combining marks, and characters from different scripts that look alike. For instance, Latin `a` and a similar-looking character in another alphabet look similar yet are distinct code points.

**Normalization does not solve all lookalike cases** (*confusables*). NFC/NFD normalize strictly by Unicode canonical rules; NFKC merges some compatibility characters yet **is not a detector for every deceptive character**.

Practical rules:

- Never strip all zero-width or formatting characters automatically, as certain emoji/script sequences require them to render properly.
- Never replace curly/straight quotes or combining marks; if policy bans a character group, **explicitly reject** at new-password creation rather than silently replacing.
- Consider plaintext-free warnings letting users know input contains leading/trailing spaces or hard-to-see control marks **at creation time** if that prevents lockouts.
- Never output passwords to logs, analytics, or tickets "to debug Unicode."
- In customer support, **never ask users to read out or send passwords**; use reset flows or diagnostic tools with synthetic data.

For **usernames and emails**, comparison policy can differ and may even require casefolding/normalization under identifier rules. **Do not carry those rules over to passwords.** Both fields sit in the same login form yet have distinct semantics and threat models.

## 13. Length and Resource Budgets for Unicode Passwords

Unicode length can change upon normalization. Some characters decompose into multiple code points; some sequences compose; UTF-8 byte counts can rise or fall. Therefore bound and test:

1. **Request size before parsing** to block giant payloads.
2. **Data type:** accept only proper password strings, preventing arrays/objects from being coerced arbitrarily.
3. **Encoding/Unicode validity** per server rules.
4. **Pre-normalization byte size** to prevent huge requests exhausting resources.
5. **Post-normalization byte size** per library/password policy limits.
6. **Concurrent KDF limit**, since Argon2id/scrypt can consume significant RAM.
7. **Consistent error policy** across registration/change/reset; at login, never reveal whether an account exists.

Maximum caps should be generous enough for passphrases and password managers yet fit service budgets. Never treat bcrypt's 72-byte cap as a universal rule limiting every KDF to 72 bytes. For Argon2id/scrypt/PBKDF2, benchmark parameters and policies independently.

### Example KDF Orchestration

~~~text
HTTP request-size limit
      |
      v
Validate input type and Unicode / encoding policy
      |
      v
Bounded byte-size checks and prepare passwordBytes
      |
      v
Acquire KDF permit (CPU/RAM concurrency limit)
      |
      v
KDF.hash or KDF.verify
      |
      v
Release KDF permit, handle result securely
~~~

**Never lower work factors or downgrade from Argon2id to fast SHA-256 when encountering complex Unicode input or high load.** The solution is admission control and safe input handling, never weakening password hashes.

## 14. Ensuring Consistency Across Lifecycle Operations

An application has at least four paths creating or verifying passwords:

| Path | How Encoding Policy Is Used | How Salt and Work Factor Are Used |
|---|---|---|
| **Registration** | Normalize/encode per current policy, store version | New hash, **fresh CSPRNG salt**, current cost |
| **Login** | Normalize/encode per **stored record's policy** | Verify with **stored salt/cost**, never generate fresh salt |
| **Password change** | Current password uses old policy; new password uses current policy | Verify old hash first; hash new password with fresh salt and current cost |
| **Password reset** | New password uses current policy after reset authority verified | New hash with fresh salt; reset token has TTL/single-use |
| **Rehash after login** | Explicitly decide whether to keep old policy or migrate after successful auth | Use verified plaintext to generate replacement hash, CAS |
| **Breached-password check** | Must align with approved evaluation rules | Never alter KDF bytes or send plaintext to third parties arbitrarily |

An easily missed bug: registration calls `NFC`, login calls `NFKC`, and reset calls `trim`. ASCII-only test suites may **miss** this bug completely. Use realistic Unicode data and verify **all endpoints**.

### When Changing Passwords, "Same Password" Must Follow Policy Semantics

Suppose a system requires the new password to **differ from the current password**. A fresh salt makes the new hash differ from the old hash, which proves nothing about whether the secrets differ. Proper logic checks **values after applying the active credential's comparison policy**, or explicitly handles policy transitions.

If you only compare raw strings for equality while the new KDF uses NFKC, two distinct raw strings could still **hash to the exact same input**. Thus "no reuse" logic must reflect the **password semantics actually accepted by the KDF**, not visual differences alone.

## 15. Timing and Account Enumeration Must Not Be Ignored

If an application tries multiple Unicode variants when an account exists, yet returns immediately when an account does not exist, total latency can diverge noticeably. Even with constant-time digest comparison primitives, these branches can still leak information:

- Whether the account record exists.
- Whether the record uses an old or new normalization policy.
- Low-cost legacy KDF vs. current Argon2id.
- Invalid Unicode input branch executing before/after account lookup.

Design should combine neutral login responses, rate limiting, KDF throttling, and real timing evaluation. A **dummy credential** can reduce latency gaps for nonexistent accounts in some models, though it must stay CPU/RAM-bounded. **Never try a cascade of normalizations just to "improve login success."**

Latency differences between missing accounts and wrong passwords can be exploited for **account enumeration**. Yet never slap on an arbitrary `sleep` and claim the whole endpoint is constant-time; analyze branches and protect at the system level.

## 16. Do Not Confuse Encoding Bugs with Cryptographic Bugs

When users report "right password, still can't log in," plausible causes include:

| Symptom | Possible Cause | Safe Diagnosis |
|---|---|---|
| Occurs only with accented Vietnamese | NFC/NFD mismatch; client/server differ | Use **synthetic passwords**, test vectors with explicit code points |
| Occurs on one OS | IME, autocorrect, encoding, or inconsistent framework | Cross-platform test with non-sensitive data |
| Occurs when pasting from password manager | Trimmed, quote-converted, newlines, or sanitizer | Inspect pipeline on staging/test account; never collect plaintext |
| Fails on long passwords with emojis | Byte limit exceeded or bcrypt truncation | Compare UTF-8 length and policy; test boundaries |
| Fails after runtime upgrade | Encoding/normalization rules or input path changed | Compare behavior on test vectors and `encodingPolicyId` |
| Only older accounts fail | Missing metadata or verify policy changed for legacy | Check schema/version; support legacy under control |
| Same password works on web, fails on mobile | Two clients alter input differently | Enforce policy on backend; compare using test data |

**Never turn on plaintext password logging** while investigating. Logs like email + password, password hex bytes, or "before/after normalize strings" contain secrets leading directly to account takeover. Log **non-sensitive error codes**, policy versions, safe length buckets, or test-environment outcomes — though even length-bucket metadata must undergo privacy review to ensure passwords cannot be inferred.

## 17. Design Mistakes to Avoid

| Mistake | Harm | Fix |
|---|---|---|
| Calling `trim()` before hashing passwords | Drops spaces without user consent | Preserve per policy, or reject explicitly if disallowed |
| Lowercasing passwords because emails are lowercased | Reduces secret distinguishability and breaks verify | Separate identifier handling from password handling |
| Client uses NFC while backend uses NFKC | No single byte rule | Backend enforces one versioned policy |
| Switching raw UTF-8 to NFC without migration | Old hashes stop verifying | Keep legacy `encodingPolicyId`, rehash under control |
| Trying raw/trim/lowercase/NFC/NFKC in bulk at login | Expands accepted password set, inflates cost | Verify strictly per stored policy and explicit allowlist |
| Comparing new and old hashes to detect password reuse | Fresh salts make hashes differ for same plaintext | Check equivalence under KDF policy |
| Using `string.length` for bcrypt byte cap | UTF-16 code units differ from UTF-8 bytes | Use byte length and handle 72-byte behavior properly |
| Truncating oversized passwords | Two different strings accepted interchangeably | Controlled rejection, no silent truncation |
| Auto-stripping invisible/ZWJ characters | Unexpectedly breaks passwords or emojis | Clear Unicode policy, no silent mutation |
| Auto-editing Vietnamese diacritics | Alters input secret and causes bugs | Never apply search sanitizers to passwords |
| Relying on OS default charset | Byte differences across services | Pick explicit, versioned UTF-8/encoding |
| Silently replacing invalid Unicode with `U+FFFD` | Multiple invalid inputs collapse into same password bytes | Reject invalid inputs per policy |
| Not capping long data before normalization/KDF | Inflates CPU/RAM load, DoS risk | Cap request, pre/post bytes, and KDF pool |
| Changing normalization when only trying to raise KDF cost | Simultaneously raises cost and alters password semantics | Separate encoding migration from hash migration |
| Logging passwords to "debug Unicode" | Leaks secrets via logs/backups | Use synthetic test vectors, log safe metadata |
| Switching to NFKC and calling it just a UI fix | Merges previously distinct strings | Evaluate and version as a credential policy change |
| Hashing directly with SHA-256 because UTF-8 looks complex | Too fast, easily guessed offline | Dedicated KDF with salt and cost |
| Rehashing old hash without valid password | Cannot produce proper hash of plaintext | Verify from valid input or reset safely |

## 18. Practical Scenarios

### Scenario A — Same Letter "é", Cannot Log In

Someone registers with `caf\u00E9` and logs in with `cafe\u0301`, which look nearly identical. The system uses raw UTF-8 without normalization.

**Analysis:** Bytes differ. Under a raw UTF-8 policy, verification cannot treat them as equal. If the product wants to accept canonical equivalence, adopt NFC consistently for new credentials and design a migration plan for old records — do not just drop `normalize` into the login endpoint.

### Scenario B — Registration Auto-Strips Trailing Space

The registration frontend calls `password.trim()` to "clean data," while the mobile login app sends the raw string. A user chooses a passphrase ending with a space.

**Analysis:** The registration hash was derived from the trimmed string. Mobile sends different bytes, causing verification to fail. Do not use `trim()` on passwords unless explicitly defined by policy. Test leading/trailing spaces across all paths.

### Scenario C — Switching Policy to NFKC Without Notice

A product wants "stronger normalization" and switches all passwords to NFKC at login, even though the DB holds raw-UTF-8 hashes. Some users had fullwidth or compatibility symbols.

**Analysis:** NFKC merges values users previously considered distinct. Old accounts can fail verification; migrated accounts accept broader variants. Version, run a security review, plan transition policy, and consider prompting users to set a new password explicitly.

### Scenario D — Bcrypt 72 Characters or 72 Bytes?

A team sets `maxLength=72` in a form and assumes every password fits bcrypt's limit. Users enter multiple emojis.

**Analysis:** JavaScript `length` counts UTF-16 code units, not UTF-8 bytes. Measure in bytes and understand exactly whether the library truncates at 72 bytes. Never silently truncate and never treat passwords differing past byte 72 as distinct secrets if truncated.

### Scenario E — Password Manager and iOS/Android Give Different Results

A user pastes a password with combining marks from a password manager. Web login succeeds; mobile app fails. The device keyboard may alter Unicode or the app runs its own sanitizer.

**Analysis:** Use fixed test vectors across clients and backend, checking UTF-8 bytes and normalization policy. Never ask the user for their plaintext password or a screenshot of the secret. Fix the processing pipeline instead of guessing edits.

### Scenario F — Rehashing to New Policy After Successful Login

A legacy account uses `utf8_raw_v0`. The user enters the right old password, and the backend wants to rehash to `utf8_nfc_v1` with current Argon2id cost.

**Analysis:** Plaintext is present in verification context to **create a new hash**, yet switching normalization can alter the accepted representation set. Authorize per policy and consider requiring an explicit password change. If only raising KDF cost, preserve the legacy encoding and migrate Unicode in a separate phase. Update credentials with CAS so another request's password change is not overwritten.

### Scenario G — Treating "Different Hash" as No Password Reuse

When a user changes their password, the app hashes with a fresh salt, sees a different hash, and skips checking against breached/previous passwords.

**Analysis:** A fresh salt always produces a different hash. When policy requires a fresh secret, check candidate equivalence against old passwords under policy, or verify against historical hashes in a protected context; never compare two differently salted encoded hashes.

### Scenario H — Shared Helper Normalizing Both Email and Password

The backend has `normalizeLoginInput()` doing `trim().toLowerCase().normalize('NFKC')` and calls it on both email and password.

**Analysis:** Identifiers and passwords have different semantics. Split `normalizeIdentifier` and `preparePasswordBytes`, select an independent password policy, store credential versions, and test every endpoint.

### Scenario I — Server Silently Replaces Malformed Characters on Decode

A client sends invalid UTF-8. The parser replaces bad bytes with `U+FFFD`, and the backend hashes the altered string silently.

**Analysis:** The result is no longer the secret the client intended; multiple malformed inputs collapse to the same value. Set policy at the transport layer and **reject invalid inputs** rather than mutating silently during password creation.

### Scenario J — Passwords with Lookalike Letters Across Alphabets

A user sets a password using letters from two visually similar scripts. Developers consider auto-"fixing homoglyphs" at login to prevent user typos.

**Analysis:** Unicode normalization is not a general confusable detector. Auto-fixing at login creates an uncontrolled equivalence web, weakening password semantics. If policy restricts certain characters, check at password creation with clear messaging; never alter content during verification.

## 19. Acceptance Test Suite

| Test Case | Expected Result |
|---|---|
| Raw UTF-8 of `caf\u00E9` and `cafe\u0301` | Different bytes; verifies strictly per stored raw policy |
| Both forms under NFC | Identical normalized bytes when policy specifies NFC |
| Both forms under NFD | Identical decomposed form when policy specifies NFD |
| Fullwidth `Ａ` under NFKC | Maps to `A` per compatibility standard |
| `①` under NFKC | Maps to `1`; verify password-merging impact |
| Password with leading/trailing spaces | Not silently trimmed |
| Password with two consecutive spaces | Not collapsed into one |
| Passwords differing in case | Not lowercased by an identifier helper |
| Password with Vietnamese diacritics and combining marks | Diacritics not stripped; consistent Unicode rule |
| Password with ZWJ / composite emojis | Format characters not stripped arbitrarily |
| Password with valid emoji surrogate pair | Encoded cleanly to UTF-8 with accurate byte length |
| String with unpaired surrogate or invalid UTF-8 | Handled per explicit policy, never silently repaired |
| Pre- and post-normalization UTF-8 limits | Rejects inputs over resource cap without silent truncation |
| Bcrypt longer than 72 bytes | Does not treat differing suffixes as separate secrets if library truncates; controlled handling |
| Web and mobile registration with identical test vector | Produces identical bytes per policy; hashes/verifies compatibly |
| Web/mobile/password-manager login | No diverging client-side mutations outside policy |
| Password reset using Unicode | Fresh hash under current policy, fresh salt, valid verify |
| Password change: old and new policies differ | Verify old under old version, hash new under current version |
| Cost-only rehash | Does not unintentionally alter Unicode semantics |
| Migration from raw UTF-8 to NFC | Legacy records still verify; controlled transition |
| Migration to NFKC | Evaluates collapsing of previously distinct passwords |
| Account lacking clear `encodingPolicyId` | No blind normalization guessing; controlled legacy/reset handling |
| Two concurrent change/rehash requests | CAS prevents overwriting newer credential |
| Single login request with multiple Unicode variants | Does not execute arbitrary KDF fallback loops |
| Nonexistent account vs. wrong password | Responses cannot easily enumerate accounts |
| Running KDF under concurrent large requests | Admission control, bounded queue, CPU/RAM within budget |
| New password hash | Argon2id/bcrypt/scrypt/PBKDF2 with unique salt and proper work factor |
| Client supplies custom normalization policy | Server does not let client dictate record verification |
| Logs, analytics, and support tickets | Contain no plaintext, normalized bytes, peppers, or sensitive credentials |
| Account with MFA | MFA not skipped because password matched or migration succeeded |

**Test suites must specify explicit byte vectors**, not just visual strings in screenshots. A test saying "user sees letter é" does not distinguish whether the app received `U+00E9` or `U+0065 U+0301`. Tests may store **synthetic passwords**, hex, and Unicode escapes; never put real user passwords into snapshots.

## 20. Pre-Deployment Checklist

- [ ] Chosen an explicit Unicode/encoding policy for passwords and documented its version.
- [ ] Backend enforces policy uniformly across registration, login, change/reset, and rehash.
- [ ] Never shares email/username normalization helpers with passwords.
- [ ] Never `trim`s, `lowercase`s, strips diacritics, or drops invisible characters outside policy.
- [ ] Tested NFC/NFD and, if supported, NFKC/NFKD differences before production rollout.
- [ ] Defined handling for invalid Unicode/UTF-8 without silent `U+FFFD` replacement.
- [ ] Enforces request-size and pre-/post-normalization byte limits suitable for algorithm and UX.
- [ ] Does not use JavaScript `string.length` as a bcrypt byte cap.
- [ ] If using bcrypt, verified 72-byte behavior, Unicode handling, and exact library implementation.
- [ ] Frontend avoids autocorrect/autocapitalize or mutating passwords outside policy.
- [ ] Supports paste/password-manager/autofill and handles IME composition cleanly.
- [ ] New hashes use a dedicated KDF with fresh CSPRNG salts and benchmarked work factors.
- [ ] Old hashes verify using exact stored salt/cost and **`encodingPolicyId`**, never generating a fresh salt on verify.
- [ ] Never runs uncontrolled raw/NFC/NFKC/trim/casefold fallbacks to force a login match.
- [ ] Migration separates encoding changes from KDF cost/algorithm changes.
- [ ] Rehashes strictly from verified plaintext or a new password after valid recovery; uses CAS/versioning.
- [ ] Never silently alters Unicode policy in a way that expands accepted passwords.
- [ ] Enforces rate limits, anti-account-enumeration, and concurrent KDF limits.
- [ ] Maintains Unicode/byte test vectors across web, mobile, backend, migration, and reset.
- [ ] Never logs or asks users to send passwords/normalized bytes for debugging.
- [ ] Verified how policy interacts with MFA, recovery, and login sessions when credentials change.

**Conclusion:** **Do not alter passwords unintentionally** requires respecting **the secret the user actually supplied** and applying **an intentional, consistent, versioned Unicode-to-bytes rule**. NFC/NFD can unify canonical representations; NFKC/NFKD also merges compatibility characters; `trim`, case changes, and stripping invisible characters are not "harmless cleanups" for passwords. When creating hashes, systems must use Argon2id/bcrypt/scrypt/PBKDF2 with fresh CSPRNG salts and appropriate costs; when verifying, they must use **the stored record's byte policy, salt, and cost**. **Consistent normalization, controlled migration, and byte-level testing** prevent locking out legitimate users while preserving credential security boundaries.
