# Maximum length of passwords and passphrases

**Chapter:** Passwords and passphrases  
**Topic:** Maximum length  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from encryption; choosing Argon2id, bcrypt, scrypt, PBKDF2, using salts, tuning costs, and protecting the login flow.

## Learning objectives

After this lesson, learners can:

1. Explain why applications must **accept sufficiently long passwords and passphrases** while still enforcing reasonable resource limits.
2. Distinguish limits by **user-perceived characters**, **Unicode code points**, **UTF-8 bytes**, and internal hashing library limits.
3. Recognize the risk that **bcrypt typically processes at most 72 bytes of input**, especially with Unicode passwords and silent string truncation.
4. Design a consistent length policy from the UI, API, normalization step, and password hashing through login verification.
5. Apply input limits to reduce resource exhaustion risk without weakening resistance to online or offline password guessing.

## 1. What problem does "maximum length" solve?

A password is a secret string provided by the user to prove identity. A **passphrase** is typically a password consisting of multiple words or a long phrase, chosen to be easier to remember than a random character string. In either case, applications must not set a length ceiling so low that users cannot use password managers, randomly generated secrets, or adequately long passphrases.

A maximum limit serves **two goals that must be balanced**:

- **Usability and account security:** do not arbitrarily reject long passwords. A limit such as 12, 16, or 20 characters can force users to shorten passphrases or alter password-manager-generated passwords.
- **Operational safety:** do not allow registration, login, or password-change requests carrying megabyte-long strings that consume excessive memory, CPU, bandwidth, Unicode normalization resources, logging, or password KDF work.

This differs from **minimum length**, which prevents overly short passwords. A system can require a minimum suited to its authentication method while accepting passwords hundreds of characters long. Do not confuse "accepts up to 256 characters" with "users should set a 256-character password."

**Reference baseline:** NIST SP 800-63B specifies that password verifiers must permit a supported maximum length of **at least 64 characters**. This is a requirement on the verifier's *ability to accept* long passwords, not a requirement that every password be 64 characters long. In practice, a wider limit such as **256 Unicode code points** may be chosen after verifying the capacity of system layers. Here, 256 is purely an implementation policy example, not a mandatory NIST or Argon2id limit.

## 2. Why do overly short limits reduce security?

Suppose product A accepts at most 16 characters, while product B accepts 256 characters. A user wanting to use a passphrase made of multiple random words and separators may be forced to shorten it or switch to a less secure pattern on product A.

An offline guessing attacker does not need to know the original password: once they hold the hash table, they can test candidate passwords using the same algorithm, salt, and parameters. Password hashing with **Argon2id, scrypt, bcrypt, or PBKDF2** makes each guess costly, but does not guarantee a predictable password will not be found. Long, randomly generated passwords expand the candidate space an attacker must search if they have no better guessing strategy.

However, **length does not equal randomness**:

| Illustrative password/passphrase | Issue or advantage | Notes |
| --- | --- | --- |
| `1234567890123456` | 16 digits with an easily predictable pattern | Long enough under some policies, yet likely in common guessing lists |
| `MatKhauCongTy2026!` | Structured around a name/context and year | Longer does not mean high entropy |
| Famous phrase from song lyrics or quotes | May appear verbatim in guessing dictionaries | Should not be used as a passphrase merely for memorability |
| Multiple **randomly and independently chosen** words | Harder to predict when drawn from a sufficiently large set | Suitable for passphrases if the generation process is genuinely random |
| Random string from a password manager | Hard to guess and easy to keep unique per service | Should not be restricted in ways that force truncation |

For example, the passphrase `bongden-maytroi-caugiay-lathom` is purely an **illustrative string**, not a recommended real password. Strength depends on how words are chosen and the attacker's ability to predict them, not solely on word or character count.

## 3. What does "one character" mean?

Password length is prone to bugs when an application accepts Unicode. There are at least four different ways to count:

| Unit | Meaning | Notes |
| --- | --- | --- |
| **User-perceived character (grapheme cluster)** | A display unit such as an accented letter or combined emoji | May consist of multiple Unicode code points |
| **Unicode code point** | A Unicode code unit value, e.g., `U+1F512` | Python `len(str)` counts code points; one grapheme may have multiple code points |
| **UTF-16 code unit** | String unit in JavaScript and the HTML `maxlength` attribute | An emoji outside the BMP typically takes two code units |
| **UTF-8 byte** | Actual byte count after encoding before passing to a library | ASCII is typically 1 byte; many accented letters/emoji use multiple bytes |

Example assuming input is represented in standard Unicode:

| Value | Code points | UTF-8 bytes | Notes |
| --- | ---: | ---: | --- |
| `A` | 1 | 1 | ASCII character |
| `á` in precomposed form (NFC) | 1 | 2 | One visible letter |
| `a` + combining acute accent (NFD) | 2 | 3 | Looks like `á`, but underlying data differs if unnormalized |
| `🔒` | 1 | 4 | Typically represented in JavaScript as two UTF-16 code units |
| `🔒🔒🔒` | 3 | 12 | Three visible symbols |

This is why the **72-byte** limit of some bcrypt implementations is not equivalent to **72 characters**. A password can be only around 20–30 Unicode characters yet exceed 72 bytes. Conversely, a 72-character ASCII string is normally exactly 72 bytes if untransformed.

**Implementation rule:** document explicitly which unit the policy uses; apply the exact same interpretation across registration, password change, login, and all clients. If using a Unicode code-point limit, avoid relying solely on JavaScript `String.length`, since it counts UTF-16 code units.

## 4. How should you choose a maximum limit?

A practical policy can be built in the following steps:

1. **Accept at least 64 characters** per the NIST reference requirement for password verifiers. When feasible, choose a higher cap such as 128 or 256 Unicode code points to support long passphrases and manager-generated passwords.
2. **Define the counting unit clearly.** For instance: "At most 256 Unicode code points after NFC normalization"; simultaneously craft a simple user-facing error message.
3. **Determine the actual byte size.** UTF-8 can require up to 4 bytes for a valid Unicode code point; if accepting 256 code points, a post-encoding limit of 1,024 bytes covers any valid string of that length.
4. **Limit request size** at the gateway/API to avoid receiving huge bodies, while ensuring valid passwords are not accidentally rejected due to JSON encoding and request metadata.
5. **Check KDF library limits** before enforcing the policy. In particular, a "accept 256 characters" rule is unsafe if a bcrypt library silently uses only the first 72 bytes.
6. **Load-test with boundary inputs** and cap password-hashing concurrency to reduce risk from concurrent requests.

The internal policy example below can serve as a starting point for discussion:

```text
Password/passphrase input
  - at most 256 Unicode code points (after NFC, if NFC is used)
  - at most 1,024 UTF-8 bytes (after NFC)
  - reject explicitly if threshold exceeded
  - never auto-truncate, trim, or change letter case
  - support copy/paste and password managers
  - separate HTTP request limit at gateway/API
  - default KDF: Argon2id, cost tuned via real benchmarks
```

The byte limit in the example aligns with the 256-code-point limit, because a valid Unicode code point encodes to at most 4 UTF-8 bytes. If an organization chooses a **lower** byte cap, explain that some Unicode passwords may be rejected even within the character limit. Do not let the UI advertise "256 characters" when the server effectively rejects a sizable portion of such long Unicode strings.

## 5. Bcrypt and the 72-byte limit: the risk of silent password truncation

Many traditional bcrypt implementations **inspect at most the first 72 bytes of a password**. Depending on library and version, longer inputs may fail with an error or be silently truncated. Never assume all bcrypt libraries handle long inputs identically.

Serious consequences of silent truncation:

- When two strings differ only **after the 72nd byte**, they can be treated as the same password in an implementation that truncates at byte 72.
- The UI may display "100-character password saved successfully" while the trailing portion never participates in verification.
- Users assume adding extra characters at the end increases unpredictability, yet the system ignores that part.
- Byte-level truncation can cut through the middle of a multi-byte UTF-8 sequence; behavior depends on how the library ingests and processes data.

Example illustrating the risk, **not a password for real use**:

```text
P1 = "A" repeated 72 times + "alpha"
P2 = "A" repeated 72 times + "beta"

If the library only inspects the first 72 bytes of input:
  effective_input(P1) == effective_input(P2)

If the library checks length and rejects >72 bytes:
  both inputs must be rejected explicitly, rather than claiming the full string was saved.
```

Similarly, 20 `🔒` symbols occupy around **80 UTF-8 bytes** despite being 20 Unicode code points. A policy "allowing 64 Unicode characters" can already exceed bcrypt's threshold if actual byte size is ignored.

### What should you do?

**For new systems:** prefer Argon2id when platform and libraries support it; scrypt is another memory-hard choice. These algorithms still need input bounds and proper benchmarking, but avoid the 72-byte input threshold characteristic of many bcrypt implementations.

**For systems currently using bcrypt:** audit library versions and existing data, and test inputs longer than 72 bytes. One of the following strategies may be needed:

- Migrate to Argon2id by verifying legacy hashes and **rehashing upon successful login** when the plaintext password is available.
- If bcrypt must remain in use, apply only a **properly designed and evaluated preprocessing scheme** for the system, with a versioned hash format, compatible verification, safe handling of all bytes/NUL cases, and secret management if peppering is used. Never arbitrarily run `bcrypt(SHA256(password))` on raw binary data or invent an ad-hoc formula.
- If long passwords cannot yet be supported as required, treat it as a **limitation to remediate**; do not claim support for lengths the system does not actually verify in full.

Above all, do not "fix" it by truncating passwords to 72 bytes in the UI or backend while still reporting registration success. That misleads users about the secret protecting their account.

## 6. How do password hashing, salts, and computational cost relate to length?

Password hashing differs from two-way encryption:

- **Encryption** allows recovering the plaintext when holding the appropriate key.
- **Password hashing** uses a dedicated derivation function to produce a one-way verifier, usually stored with a **unique random salt per password** and algorithm/cost information.

At verification, the server runs the candidate through the exact KDF with the associated parameters and salt, then checks the result via the library API. The hash record can have a length determined by the algorithm and storage format, **not by the character count of the user's password**.

For example, an Argon2id stored string typically encodes the algorithm name, version, memory/time/parallelism parameters, salt, and derived output. A 100-character passphrase **does not necessarily** produce a hash string 10 times longer than a 10-character password. Therefore, do not set a low maximum length out of a misconception that the entire password must fit in a DB column.

| Component | Impact on brute force | Impact on maximum length |
| --- | --- | --- |
| Unpredictable password/passphrase | Increases candidates to test under a sound model | Policy must let users enter sufficiently long strings |
| Unique salt per record | Prevents reusing precomputed work and exposing matching passwords | Salt does not dictate the maximum accepted character count |
| Argon2id/scrypt | Imposes time and memory cost per attempt | Needs resource caps, yet gives no reason for a low ceiling like 16 characters |
| bcrypt | Slows each attempt via work factor | Many implementations have a 72-**byte** limit that must be handled explicitly |
| PBKDF2 | Raises cost via iteration count | Check limits of the specific API, input encoding, and library |
| Rate limit/MFA/passkeys | Reduces attack effectiveness via online endpoints | Does not replace full password verification and a secure KDF |

**Performance note:** KDF cost is relatively stable per its configured parameters, yet receiving and handling huge input strings still consumes resources during JSON decoding, Unicode conversion, normalization, memory allocation, and passing across system layers. This is why a **broad yet finite maximum limit** combined with concurrency controls is required.

## 7. Unicode normalization: policy must remain stable between registration and login

Two strings that look identical on screen can have different Unicode representations. For example, `á` can be a precomposed character or a combining sequence of `a` plus an acute accent. If the app hashes one form at registration but submits the other at login, verification can fail.

One approach is applying **NFC normalization** consistently before hashing and verifying. However, this rule must be designed to product requirements and applied **from the outset** or accompanied by a compatibility plan for stored credentials. Never arbitrarily change normalization policies between releases without accounting for existing users.

Specifically:

- Never auto-`trim()` leading or trailing spaces. Spaces can be a valid part of the password.
- Never automatically lowercase all characters or strip diacritics.
- Never transform Unicode arbitrarily to "simplify for convenience"; compatibility normalizations like NFKC can collapse distinct characters in ways users do not expect.
- If applying NFC, perform it **identically** across password creation, change, login, hash upgrade, and password reset flows.
- When migrating an old policy to a new one, you may need to store an **input-processing rule version** per verifier, verify under the old policy, and generate a new hash once verification succeeds.

Length counting must also run on **the exact input value that will be fed to the password KDF**, because that is the string the system actually verifies.

## 8. Python example: length checks before Argon2id

The snippet below illustrates a policy of **at most 256 Unicode code points and 1,024 UTF-8 bytes after NFC normalization**. This is an illustrative policy showing how to guard inputs; production values must be aligned with product requirements and load testing.

```python
# Install library in the project environment:
# python -m pip install argon2-cffi

import unicodedata

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MAX_CODEPOINTS = 256
MAX_UTF8_BYTES = 1024

# Illustrative parameters; benchmark and select per current guidance.
password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def prepare_password(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Invalid password.")

    # Preserve leading/trailing spaces; never alter letter case.
    normalized = unicodedata.normalize("NFC", value)
    utf8_length = len(normalized.encode("utf-8"))

    if len(normalized) > MAX_CODEPOINTS:
        raise ValueError("Password exceeds the allowed length.")

    if utf8_length > MAX_UTF8_BYTES:
        raise ValueError("Password exceeds the allowed size.")

    return normalized

def create_password_hash(raw_password: str) -> str:
    password = prepare_password(raw_password)
    # The library generates a random salt and embeds parameters in the hash string.
    return password_hasher.hash(password)

def verify_password(raw_password: str, stored_hash: str) -> bool:
    try:
        password = prepare_password(raw_password)
        return password_hasher.verify(stored_hash, password)
    except (ValueError, VerificationError, InvalidHashError):
        return False
```

Points to consider when moving this example toward production:

1. **Check minimum length** per the actual authentication policy during creation/change flows; this example focuses only on the upper bound.
2. **Bound HTTP body size** and JSON decoding at the gateway/server before allocating excessive resources; the function above only checks once a `str` object exists.
3. **Apply rate limiting and cap concurrent KDF calls** on the login endpoint so attackers cannot send bursts of valid-length requests to exhaust CPU/memory.
4. **Never log passwords**, even when rejected for being too long.
5. **Do not apply this function verbatim to verify legacy hashes** if accounts were created under different normalization rules or length bounds; implement versioned compatibility logic.
6. **Use the library's verify API**, rather than comparing two hash strings manually or attempting to decrypt hashes back to plaintext.

With a 256-code-point cap, input memory and processing costs remain bounded while still accepting passphrases well beyond the 64-character mark.

## 9. UI, API, library, and DB must align

Maximum-length bugs often arise when layers enforce **different limits**. For instance, the UI allows 256 characters, the API allows only 128 bytes, bcrypt truncates at 72 bytes, and a mobile client sends only 64 characters due to a legacy widget. As a result, passwords are stored and checked as different strings.

```mermaid
flowchart TD
    A["User enters password or passphrase"] --> B["UI supports paste/autofill; displays accurate policy"]
    B --> C["Gateway limits request body"]
    C --> D["API decodes and normalizes Unicode consistently"]
    D --> E{"Input within published limits?"}
    E -->|No| F["Reject explicitly; do not truncate; never log secret"]
    E -->|Yes| G["KDF fully supports this length"]
    G --> H["Store hash + salt + parameters; never store plaintext"]
    H --> I["Verify with same policy on login"]
```

| Layer | What to verify | Common mistakes |
| --- | --- | --- |
| Web UI | Length messaging, copy/paste, password managers, Unicode | HTML `maxlength` counts UTF-16 code units and may reject emoji prematurely |
| Mobile | Input attributes, character/byte caps, keyboard handling | Client silently truncates passwords before calling the API |
| Gateway | Body limits accommodating JSON, TLS, request size | Body blocked despite valid password because escaping/metadata inflates byte count |
| Backend | Normalization, correct unit counting, explicit rejection, consistent rules | Registration accepts long strings while login truncates differently |
| KDF | Input limits, cost, byte encoding, library version | bcrypt ignores input past 72 bytes |
| DB | Column length for **encoded hash string** and parameters | Using `VARCHAR(64)` too small for metadata-rich hashes, or storing plaintext |
| Migration | Verify legacy hashes under exact legacy algorithm/policy | Switching rules locks many users out |

Note for web UIs: `<input type="password" maxlength="256">` can enforce limits in **UTF-16 code units**, differing from a 256-Unicode-code-point policy. If you need exact code-point enforcement, check with an appropriate client-side helper for user feedback, and treat **backend validation** as the authoritative source of truth.

## 10. Why not allow unlimited length?

"No password length limit" sounds user-friendly, yet creates a denial-of-service surface when an endpoint runs CPU/memory-heavy password hashing.

A single login request incurs costs at multiple points:

- Receiving network data, buffering the body in memory, parsing JSON, and allocating strings.
- Normalizing Unicode, UTF-8 encoding, and copying buffers.
- Querying the DB, invoking the password KDF, and managing verification queues.
- Faulty logging/tracing that floods observability pipelines.

If a password verification endpoint uses about 64 MiB per Argon2id invocation, just **50 concurrent verifications** consume roughly **3.2 GiB** of memory for the KDF alone, excluding overhead. Cost comes primarily from configuration and concurrency; megabyte-scale inputs add data-handling overhead on top. Hence both **input bounds and concurrency management** are needed, not just one of the two.

A sound design can:

- Reject request bodies exceeding a reasonable threshold before parsing.
- Enforce password length/size limits before entering the password KDF.
- Rate-limit by account, source, and risk signals; apply MFA or passkeys where suitable.
- Cap active hash/verify tasks, configure timeouts, and use bounded queues.
- Measure p95/p99 latency when many verification requests arrive simultaneously.

Do not use "start hashing a huge string and see if it errors" as the sole way to enforce limits. Defending against online brute force is the job of the **login flow**, while offline cracking resistance depends primarily on the **password KDF and password quality** once the hash table is leaked.

## 11. JavaScript example: distinguishing code points from UTF-16 length

This snippet demonstrates why checking `password.length` may not match the number of Unicode code points:

```javascript
const password = "🔒".repeat(30);

console.log(password.length);         // 60 UTF-16 code units
console.log([...password].length);    // 30 Unicode code points
console.log(new TextEncoder().encode(password).length); // 120 UTF-8 bytes
```

If an application uses a 256-Unicode-code-point policy, the frontend can use an appropriate counter for **informational display**; the backend must still validate independently. Using `[...password]` is convenient for small examples yet allocates memory proportional to input; for potentially huge payloads, bound payload size at the transport layer before string processing.

Do not rely on character counts to guarantee users enter strong secrets. A string repeating 100 emoji can still be easy to guess; a passphrase of independently and randomly chosen words can be stronger despite being shorter.

## 12. Flawed decisions and how to fix them

| Flawed design | Risk | Remediation |
| --- | --- | --- |
| 16-character limit because "DB lacks space" | Users cannot use long passphrases; misconception about how password hashes are stored | Store properly formatted hash strings and raise input limits appropriately |
| Accepting 100 characters while silently passing the first 72 bytes to bcrypt | The trailing part does not participate in verification | Check library behavior, migrate to an appropriate KDF, or run a controlled migration |
| Counting `String.length` on web and UTF-8 bytes on server without explanation | Unicode passwords rejected inconsistently | Publish the counting unit and unify validation across all layers |
| Auto-`trim()`ming passphrases assuming spaces are accidental | Mutates the user's secret without their knowledge | Preserve spaces; normalize only per the designed policy |
| Allowing unlimited bodies because hashes are fixed-length | Risk of CPU/memory/bandwidth exhaustion before the KDF | Bound request bodies, input length, request rate, and concurrency |
| Changing normalization without versioning | Legacy hashes may fail to verify | Retain old processing version for verification and migrate after successful auth |
| Login rejects passwords longer than registration allowed | Users locked out of accounts | Share processing/limit rules and add regression tests |
| Registration succeeds despite truncated input | Users believe their full password was saved | Reject explicitly if limits are exceeded; never silently truncate |

## 13. Boundary and compatibility testing

Assume the illustrative policy supports up to **256 Unicode code points after NFC** and **1,024 UTF-8 bytes**. Scenarios to test:

| Input or scenario | Expected outcome |
| --- | --- |
| 64 valid ASCII characters | Accepted if other rules pass |
| 256 valid ASCII characters | Accepted |
| 257 ASCII characters | Explicitly rejected at registration/password change |
| 256 single-code-point emoji (4 bytes each) | Accepted for **length** if limits are 256 code points and 1,024 bytes |
| 257 single-code-point emoji | Rejected for exceeding 256 code points |
| Precomposed NFC letter and decomposed NFD letter | Verified consistently under the published normalization policy |
| String with leading, trailing, or internal spaces | Never silently `trim`med |
| 72 bytes and 73 bytes while legacy bcrypt is still used | Explicit tests of library behavior; no silent data loss |
| Multi-byte password, 100 bytes long but fewer than 64 code points | Accepted if policy allows and the KDF processes the full input |
| Megabyte-sized request body | Blocked by resource quotas prior to expensive operations |
| Two passwords differing only after byte 72 | Distinguished properly under a KDF/configuration supporting long passwords |
| Registered on web, logged in on mobile | Identical password handled identically |
| Account with legacy hash and policy version | Verified under exact legacy rules; safely migrated at login |
| Many concurrent valid requests at maximum length | Latency and memory stay within budget, resisting easy DoS |

Tests should use **synthetic strings** or randomly generated test values. Never place real passwords in logs, bug reports, or widely shared test fixtures.

### Specific testing for legacy bcrypt

An essential regression test is creating two passwords that differ only after the first 72 bytes and checking whether the current library rejects them or treats them as identical. Behavior depends on the bcrypt version; **never assume** the library always silently truncates. In environments with legacy data, changing policies must not accidentally lock out existing users. During upgrades, store the legacy hash format and verify according to what was actually used when creating the record.

## 14. Self-check questions

**Question 1.** Does "NIST requires a maximum length of at least 64 characters" mean users must create passwords at least 64 characters long?

**Answer:** No. That is the capacity a verifier must **permit and accept**, not a mandate that every user enter 64 characters. Minimum length is a separate policy rule.

**Question 2.** Why can 30 emoji exceed 72 bytes while still being fewer than 72 characters by Unicode code points?

**Answer:** A single emoji typically encodes to 4 UTF-8 bytes, so 30 emoji occupy around 120 bytes despite having 30 Unicode code points.

**Question 3.** Why shouldn't you truncate long passwords down to 72 bytes before calling bcrypt to "avoid errors"?

**Answer:** Truncation excludes the remainder from verification and can cause two distinct passwords to be treated as equal. Either enforce a transparent limit or migrate to a KDF that supports the full advertised length.

**Question 4.** Since Argon2id produces hashes of relatively fixed length, should the API allow users to submit 100 MB passwords?

**Answer:** No. Huge inputs still impose network, allocation, decoding, normalization, and memory overhead; oversized requests create resource-exhaustion risk. Reasonable bounds and KDF concurrency controls are necessary.

**Question 5.** Why is applying NFC normalization only in registration and not in login wrong?

**Answer:** Two visually identical Unicode representations can yield different byte sequences, causing verification to fail. Input handling policies must be consistent and include a compatibility strategy for legacy hashes.

**Question 6.** Is a long passphrase taken from a famous quote definitely safer than a shorter random password?

**Answer:** No. Attackers can try famous quotes early using dictionaries and rules. Length should be paired with unpredictability, uniqueness, and proper password hashing.

## Conclusion

A secure password hashing system should **allow sufficiently long passwords and passphrases**, while **deliberately rejecting inputs that exceed resource bounds**. Separate Unicode code points from UTF-8 bytes, explicitly handle the 72-byte limit common in bcrypt, strictly avoid silent password truncation, and ensure the frontend, backend, KDF, and authentication flows enforce the same policy. Combine unpredictable passwords, unique salts, Argon2id or a suitable KDF, load-tested cost parameters, and brute-force defenses on the login flow.

## References

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — password policies, length, and input handling.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication guidance, password length, and brute-force controls.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, and cost parameters.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 technical specification and parameters.
