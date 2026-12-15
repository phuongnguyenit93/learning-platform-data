# Limitations of bcrypt

**bcrypt** is a widely used password-hashing algorithm for storing and verifying passwords without keeping original passwords in the database. bcrypt provides **unique salts** and a *cost factor* to make testing a candidate password far more resource-intensive than calling SHA-256 or SHA-512 directly. However, bcrypt carries **limitations around input length, memory characteristics, version compatibility, and performance tuning** that engineering teams must understand before deploying or maintaining a login system.

This lesson belongs to the **bcrypt** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Toward the goal of storing and verifying passwords securely against offline guessing, it answers: **how far does bcrypt protect you, and which scenarios require extra care?** The material connects bcrypt with salting, cost selection, Argon2id, scrypt, PBKDF2, hash upgrades, and login-flow defenses.

> **Main message:** bcrypt can remain a suitable option for **verifying existing hashes** when backed by a maintained library, unique salts, and adequate cost. However, many bcrypt implementations impose an effective **72-byte input limit**, lack a tunable RAM parameter like Argon2id, and do not on their own stop attacks using leaked passwords, phishing, or online guessing.

## 1. What Does bcrypt Protect, and What Does It Not?

At registration, the server can use bcrypt to create a stored record:

```text
New password
    |
    +-- unique random salt for the record
    +-- server-policy cost
    |
    v
  bcrypt  --------------------------> hash string to store

At login:
Candidate password + stored hash string
    |
    v
  bcrypt library verify -----------> valid / invalid
```

After a database breach, someone holding the hash and salt cannot **decrypt** bcrypt to immediately reveal the original password. However, they can pick a candidate, run bcrypt with that salt and cost, and compare against the stored output. Thus, bcrypt raises the **cost per guess**, rather than making guessing impossible.

| Scenario | How bcrypt helps | Remaining limitations |
| --- | --- | --- |
| Breach of dump containing hashes and salts | Makes each candidate test more CPU-expensive than fast hashes | Weak passwords can still be cracked via dictionaries or common patterns |
| Two users choose the same password | Unique salts normally make hashes differ | Salts do not prevent users from reusing passwords across sites |
| Attacker already knows plaintext from another service | Current service's hash leaks no extra info about the original password | The valid password can still be replayed directly against the login endpoint |
| User tricked into typing password on a phishing site | No effect before the password reaches the real server | Requires phishing defenses, MFA/passkeys, and device protection |
| High-volume online guessing | Each verification incurs computational cost | Requires rate limiting, abuse detection, and resource caps |
| Server compromised while handling logins | Stored hashes remain non-plaintext | Adversaries can capture live passwords at input or steal sessions |

bcrypt is a **one-way password hash**, unlike **ordinary encryption** using a key that allows decryption. Systems must never store encrypted passwords to decrypt on each login merely for convenience.

## 2. The Most Important Limit: 72 **Bytes**, Not 72 Characters

This is easily overlooked when applications support long passwords or Unicode passwords. By design and in practice across many bcrypt versions, only the **first 72 input bytes** affect the output. Bytes after position 72 may be **silently ignored** in older libraries. Some modern library versions have switched to **throwing an error** when input exceeds 72 bytes; exact behavior must be verified on the running version.

Suppose an older implementation **silently truncates** past 72 bytes:

```text
P1 = [same 72 bytes] + "A"
P2 = [same 72 bytes] + "B"

old_bcrypt(P1, salt, cost) == old_bcrypt(P2, salt, cost)
```

In that situation, **the differing suffix does not participate in verification**. Users may believe they have a longer password, while the system actually checks only a prefix. This example illustrates *the behavior of a silently truncating implementation*; not every modern library accepts inputs beyond 72 bytes.

### Why does Unicode make this mistake easy to trigger?

Visible character count does not necessarily equal UTF-8 byte count:

| Illustrative mock password | Character count via Python `len` | UTF-8 bytes | Meaning |
| --- | ---: | ---: | --- |
| `"a" * 72` | 72 | 72 | Exactly at the 72-byte limit |
| `"a" * 73` | 73 | 73 | One byte over the limit |
| `"é" * 36` | 36 | 72 | Exhausts the limit in just 36 characters |
| `"é" * 37` | 37 | 74 | Exceeds limit despite fewer than 72 characters |
| `"🔒" * 18` | 18 | 72 | Each symbol takes 4 UTF-8 bytes |
| `"🔒" * 19` | 19 | 76 | Exceeds 72 bytes with only 19 symbols |

Counting bytes in Python:

```python
samples = [
    "a" * 72,
    "a" * 73,
    "é" * 36,
    "é" * 37,
    "🔒" * 18,
    "🔒" * 19,
]

for value in samples:
    print(len(value), len(value.encode("utf-8")))
```

This code prints only the **character and byte counts of sample strings**; never use it on real passwords or log user passwords. With Unicode, accented characters can also have different code-point encodings (*Unicode normalization*); code-point counts, visible characters, and byte counts can all diverge.

### Consequences of silent truncation

- Two passwords differing **after byte 72** can verify interchangeably.
- Changing a password only in the suffix may **leave the effective secret unchanged** on an older system.
- Enforcing length limits with `len(password)` instead of UTF-8 byte count may accept inputs that the bcrypt library does not process as users expect.
- When migrating to an algorithm that processes the **entire password**, rehashing logic can inadvertently change the actual secret used for verification.

**Never silently truncate passwords** in an application. If you must create new bcrypt hashes and the library enforces a 72-byte cap, define a clear input policy, check **byte length after encoding**, return clear errors, and apply it consistently across registration, password change, and login. For systems needing longer passwords/passphrases, consider **migrating to Argon2id** instead of degrading UX to fit an older algorithm.

## 3. Silent Truncation, NUL Bytes, and Input Encoding Issues

You cannot treat `password` as an abstract "character string" and leave each language or library to pick the bytes passed to bcrypt. What must remain consistent across every verification is the **exact byte representation** of the password.

**Differences that can change results:**

1. **Character encoding:** visually identical characters yield different input bytes depending on whether a backend uses UTF-8, UTF-16, or another encoding.
2. **Unicode normalization:** an accented letter can be represented as a precomposed character or a base character plus combining mark. If a system normalizes on signup but skips it on login, valid passwords can be rejected.
3. **Byte/string slicing:** slicing a Unicode string by bytes carelessly can leave invalid UTF-8 sequences or silently discard trailing characters.
4. **NUL bytes (`0x00`):** implementations relying on NUL-terminated strings or special binary handling can behave differently. Never assume every modern bcrypt library handles NUL bytes identically.
5. **Inconsistent pre-processing:** trimming whitespace, lowercasing, or stripping/adding accents during hashing without doing the exact same during verification breaks compatibility and may lower unpredictability.

For new applications, adopt a **consistent, testable, documented** input policy using a trusted library and avoid altering user passwords. Where legacy deployments used special encoding/normalization rules, preserve accurate verification of legacy records during transition; never change rules system-wide abruptly and lock users out.

### Why not arbitrarily "pre-hash before bcrypt"?

A frequently suggested workaround for the 72-byte limit is computing a fast digest of the full password and feeding that digest to bcrypt. However, **adding a custom pre-hash step** introduces new pitfalls:

- A **raw binary digest** can contain NUL bytes; with older bcrypt input handling, this causes silent data loss.
- Using SHA-256 encoded as **hex** or Base64 produces a different format than raw digest bytes; changing formatting across deployments makes **old records unverifiable**.
- Some "pre-hash then bcrypt" designs suffered flaws when pre-processing lacked domain separation, reused public hash values, or misused secrets; never copy unvetted recipes blindly.
- Changing derivation steps **without versioning the scheme** complicates upgrades, recovery, and auditing.

If bcrypt compatibility is strictly mandatory alongside very long passwords, use only an **evaluated and well-documented pre-hashing scheme** per library/architecture security guidance (for example, an HMAC-based design with safe output encoding and proper pepper management if required). In most new systems, **Argon2id** with a modern password-hashing interface is a cleaner solution.

## 4. bcrypt Increases CPU Cost Without Tunable Memory Cost Like Argon2id

bcrypt uses a Blowfish-based derivation with key-setup rounds controlled by cost. Implementers usually see `rounds` or `cost`, such as `cost=12`. Internal work scales roughly exponentially in base two as cost rises:

\[
\text{work} \propto 2^{\mathrm{cost}}.
\]

This is a relative computational cost model; it **does not** mean `cost=12` runs 12 rounds or takes 12 seconds. Increasing cost by one roughly doubles the work, though actual measured latency depends on library, CPU, concurrency, cache, and host environment.

| Illustrative cost | Relative work scale | Relative to cost 10 |
| ---: | ---: | ---: |
| 10 | \(2^{10}\) | 1× |
| 11 | \(2^{11}\) | 2× |
| 12 | \(2^{12}\) | 4× |
| 13 | \(2^{13}\) | 8× |
| 14 | \(2^{14}\) | 16× |

This table shows **relative scaling by cost**, not absolute timing benchmarks, GPU guessing rates, or a recommendation that every service use cost 14.

### Memory-hardness limits

bcrypt requires internal memory for computation, yet it lacks an **independently tunable large memory parameter** like Argon2id's `memory_cost`, or scrypt's parameters capable of allocating large working buffers. Consequently, bcrypt is typically described as **primarily CPU-bound**, offering limited ability to raise **RAM/VRAM cost per guess** by policy.

This matters when attackers deploy GPUs or ASICs to test candidates in parallel:

- **Argon2id and scrypt** can configure substantial working memory per computation, increasing the memory capacity and bandwidth needed to crack in parallel.
- **bcrypt** still incurs computational expense and is not "free" on GPUs/ASICs, yet it cannot scale working memory to tens of MiB like Argon2id.
- **PBKDF2** increases PRF/HMAC iterations and is primarily CPU/compute-bound without a comparable large-memory parameter.

This does not mean bcrypt is "broken" or that **all bcrypt hashes are insecure**. Effective protection depends on password quality, salt, cost, library, attacker hardware, and context. Still, when choosing a new mechanism, **Argon2id** is generally preferred for its tunable memory, time, and parallelism.

## 5. Cost Limits and Server Overload Risk

Raising cost makes every attacker guess **more expensive**, yet also makes **every legitimate signup/login** slower. A service processing a few verifications per second faces very different load than one handling thousands of concurrent requests.

Qualitative illustration: if `cost=12` measures 200 ms for a single verify on a test machine, bumping to `cost=13` **may** roughly double the work, yet you cannot assume every request's latency will be exactly 400 ms. When concurrent requests contend for CPU, p95/p99 latency can climb much more steeply.

When tuning cost, measure:

| Criterion | Questions to answer |
| --- | --- |
| **Latency** | What are p50/p95/p99 latencies for login and password reset? |
| **CPU and concurrency** | How many concurrent bcrypt checks can run without excessive queuing? |
| **Resource limits** | Are containers/hosts CPU-throttled or sharing resources with other services? |
| **Anomalous login traffic** | Can bots send request floods forcing CPU-heavy KDF work? |
| **Legacy vs. new hashes** | How are accounts on older costs verified and upgraded? |
| **Protection goal** | Does the increased cost provide meaningful offline resistance within operational budgets? |

Start from current library guidance and organizational policy, then **benchmark on real hardware under representative load**. Capping concurrent verifications, rate limiting, credential-stuffing detection, and bounded queuing mitigate **denial-of-service** risks when per-verification cost rises.

Never raise cost so high that legitimate users struggle to log in. Likewise, never drop cost too low solely because of a benchmark on a slow machine; consider architecture, capacity scaling, and access controls.

## 6. bcrypt Salt and Hash Format: A Strength That Requires Compatibility Care

A standard bcrypt hash is stored as a `modular crypt` string of roughly **60 characters**, represented as:

```text
$2b$12$<22 encoded salt chars><31 encoded hash chars>
 |  |             |                     |
 |  |             |                     +-- verification portion
 |  |             +-- unique salt for record
 |  +-- cost = 12
 +-- bcrypt variant identifier
```

**The layout above is illustrative**, not a valid hash to pass into a library for verification. Real strings normally contain:

- **Prefix/variant identifier** such as `$2a$`, `$2b$`, and in some ecosystems `$2y$`.
- **Encoded cost** so verification runs at the exact setting used at creation.
- **128-bit random salt**, normally encoded as 22 characters in bcrypt's alphabet.
- **Hash output portion**, normally encoded as 31 characters.

The salt is **not secret** and must be randomly generated **per record**; libraries can generate salts via APIs like `gensalt`. Two accounts with the same password and different salts normally produce distinct hashes. During verification, the library extracts cost and salt from the record rather than creating a new salt.

### Notes on `$2a$`, `$2b$`, and `$2y$` prefixes

Prefixes reflect **implementation history and compatibility bug fixes** and must not be treated as arbitrary labels interchangeable via string edits. Some older versions had quirks when interpreting input bytes, so rewriting a prefix character by character **is not equivalent to a safe rehash**.

When handling legacy bcrypt records:

1. Identify the **library and version that created** the hashes, if possible, along with input encoding/password rules.
2. Check whether the current library **supports verifying that prefix**; not all libraries support every variant.
3. Use **compatibility test vectors** prepared safely for legacy data, especially for multi-byte characters or inputs over 72 bytes.
4. Verify in the old format before **rehashing under current policy**; if verification cannot be trusted, move to a **secure password reset**.

Never issue new hashes using an old prefix merely to match familiar data formats, and never rewrite `$2a$` to `$2b$` in the database to "upgrade" hashes, as doing so can break verification or alter legacy semantics.

## 7. Python Example: Creating and Verifying bcrypt Within the Byte Limit

The example below uses Python's `bcrypt` library. Under this illustrative policy, it **rejects inputs exceeding 72 UTF-8 bytes** before creating or verifying a hash. This avoids relying on whether a library version silently truncates or throws an error past the limit.

```python
import bcrypt

MAX_BCRYPT_PASSWORD_BYTES = 72
EXAMPLE_COST = 12  # Illustrative only; benchmark before deploying.


def _utf8_bcrypt_input(password: str) -> bytes:
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError("Password exceeds bcrypt's 72-byte input limit")
    return encoded


def create_bcrypt_record(password: str) -> bytes:
    candidate = _utf8_bcrypt_input(password)
    salt = bcrypt.gensalt(rounds=EXAMPLE_COST)
    return bcrypt.hashpw(candidate, salt)


def verify_bcrypt_record(password: str, saved_hash: bytes) -> bool:
    try:
        candidate = _utf8_bcrypt_input(password)
        return bcrypt.checkpw(candidate, saved_hash)
    except ValueError:
        # Real applications should distinguish config/data errors in secure
        # technical logs without exposing details in login responses.
        return False


record = create_bcrypt_record("example-only-unique-password")
assert verify_bcrypt_record("example-only-unique-password", record)
assert not verify_bcrypt_record("wrong-password", record)
```

Key takeaways:

- `bcrypt.gensalt()` uses the library's proper random source to create a new salt and embed cost. **Each hash needs its own unique salt**.
- `bcrypt.hashpw()` creates the hash; `bcrypt.checkpw()` checks the candidate against the stored hash. Never write custom hash comparison functions or call `gensalt()` on verification.
- `password.encode("utf-8")` is applied consistently here; **never silently trim, lowercase, or mutate input characters**.
- Services must add password-policy validation, suppress plaintext logging, cap resources, and manage errors before production use.
- Hashes are handled as `bytes` in the snippet. If your database stores strings, convert strictly using the library's ASCII representation without modifying the hash content.

**Important limitation of the example:** rejecting >72-byte inputs only works cleanly when the application controls a fresh bcrypt policy. For **silently truncated legacy data**, enforcing this directly can block users with previously accepted long passwords even though their prefix used to verify. Legacy migration paths require separate analysis below.

## 8. Why You Cannot Rely on a bcrypt Hash to Detect >72-Byte Passwords

A bcrypt record can reveal **cost, salt, output, and prefix**, yet normally **records nothing about the original password's length**. If an older library truncated from byte 73 onward before hashing, the stored value does not show whether the user typed 72 bytes or 100 bytes.

Suppose a user registered the string:

```text
P = <first 72 bytes> + <user-chosen suffix>
```

On an older silently truncating system, verification can accept **any suffix** after the first 72 bytes. This creates a hazard when upgrading to Argon2id (which processes the entire input passed to it):

1. The user enters `<first 72 bytes> + "suffix-1"`.
2. Legacy bcrypt verifies successfully even though the original password may have ended in `"suffix-2"`.
3. If the app **automatically rehashes the full entered string** with Argon2id, it effectively adopts `"suffix-1"` as the new password even though legacy bcrypt **never validated differences in suffixes**.

That is not an equivalent conversion and can cause **lockouts or unintended secret changes**. Furthermore, an adversary knowing the 72-byte prefix could choose an arbitrary suffix and manipulate the migration.

### Safe strategy for silently truncated legacy records

- **Identify at-risk account cohorts** from historical library versions, operating timelines, and input policies. Never assume database hashes record original password lengths.
- **Never automatically rehash full candidates longer than 72 bytes** after merely verifying them with silently truncating bcrypt. That verification does not prove the suffix.
- **Require a new password through a secure flow** whenever the full legacy password cannot be trusted; apply appropriate identity verification, MFA, and anti-hijacking controls during reset.
- **Record algorithm version and migration state** in metadata; verify legacy credentials under the exact old scheme while still allowed, then transition users to the new policy.
- **Never silently truncate to 72 bytes when migrating to Argon2id**, as that locks in a weaker secret than users expected and makes new login rules confusing.

For legacy passwords unlikely to have exceeded the limit, upgrading from bcrypt to Argon2id **after valid verification** is viable once encoding, compatibility, and the legacy edge cases above are resolved. Accounts that stay inactive throughout migration may require a reset rather than keeping legacy bcrypt indefinitely.

## 9. Migrating bcrypt to Argon2id Across the Hash Lifecycle

A general migration model:

```mermaid
flowchart TD
    A["User logs in"] --> B["Read stored algorithm, prefix, and hash"]
    B --> C{"Record type?"}
    C -->|Current Argon2id| D["Verify and continue auth checks"]
    C -->|Legacy bcrypt| E["Verify with compatible verifier"]
    E --> F{"Length / legacy scheme trustworthy?"}
    F -->|No| G["Require secure password reset"]
    F -->|Yes| H["Create new Argon2id hash with unique salt"]
    H --> I["Write conditional update, keep metadata"]
    I --> D
```

Core requirements:

1. **Store algorithm identifiers:** via formats like `$2b$...` or explicit metadata; Argon2id uses `$argon2id$...`. Never force legacy records through the new algorithm without dispatching properly.
2. **Verify with the right library:** legacy bcrypt hashes must be checked under exact byte rules and compatible versions. Never pass a bcrypt string into `Argon2id.verify`.
3. **Decide whether rehashing is safe:** explicitly check for legacy truncation, Unicode rules, and pre-processing.
4. **Hash the newly verified password:** the Argon2id library generates a **fresh salt**, applies memory/time costs tuned on real load, and records metadata.
5. **Atomic/conditional updates:** replace the record only if the original hash has not already been updated by a concurrent password change.
6. **Track progress:** monitor remaining bcrypt counts, prefix variants, login latency, verify failures, and accounts needing resets.

You cannot "raise cost" on bcrypt or convert to Argon2id **merely by rehashing the old hash string** and pretending it represents the original password. Hashing a hash creates a different secret under a different protocol rather than verifying the user's password.

If the old hash database was already stolen, migrating to Argon2id **does not revoke the attacker's old copy**. Evaluate mandatory resets, session revocation, and user notifications based on incident severity.

## 10. bcrypt Also Has Login-Flow-Level Limitations

Even a system with strong cost and unique salts can suffer account takeovers if the login flow is unprotected:

| Threat | Does bcrypt solve it alone? | Complementary controls |
| --- | --- | --- |
| **Credential stuffing** with passwords leaked elsewhere | No; the adversary already knows the valid plaintext | Unique passwords per service, MFA/passkeys, anomalous login detection |
| **Online brute force** | Does not block requests; higher cost can even burn server CPU | Multi-signal rate limits, quotas, concurrent verify caps, bot detection |
| **Phishing / fake login pages** | No; passwords can be captured before hashing | Passkeys/WebAuthn, anti-phishing, UI and domain protections |
| **Password leaks in logs/traces** | No | Redaction; keep passwords out of URLs, analytics, and event pipelines |
| **Transport eavesdropping** | No | TLS and session protection |
| **Weak, common passwords** | Each guess costs more CPU, yet common candidates are tried first | Check breached/common password lists; support password managers and random passphrases |
| **Cookie / refresh-token theft** | No | Secure cookies, token lifecycle management, revocation, and session monitoring |
| **Weak account recovery** | No | Single-use, short-lived reset tokens, verification, and anti-abuse controls |

**Salts** do not need to be secret. **Peppers**, if used, must stay separate from the database and be managed as server-side secrets, yet **do not replace** KDFs or salts. Never concatenate a pepper directly onto passwords before bcrypt, because the **72-byte input limit** can truncate the pepper or break expected behavior. Using a pepper with bcrypt requires a vetted construction and an explicit key-rotation plan.

Real login endpoints must also handle obsolete or malformed records without leaking account existence; this does not mean every request must perform an equally expensive bcrypt call in all cases, but rather requires designing and measuring proper anti-enumeration controls.

## 11. Practice Scenario: 100-Character Policy While Hashing Only 72 Bytes

**Context:** An application permits passwords up to 100 characters in its signup form. Its backend runs an older bcrypt version that **silently discards bytes from position 73 onward**. The product team recently rolled out Unicode support and encourages long passphrases.

A user creates a password with 70 ASCII characters plus two `🔒` symbols. The ASCII portion takes 70 bytes, and each symbol takes 4 bytes, totaling **78 bytes**. Because legacy bcrypt only processes the first 72 bytes, data past byte 72 does not enter the hash.

**Consequences:**

- The UI may show "72-character password, very strong," while the backend checks only the **first 72 bytes**, potentially slicing right through the UTF-8 encoding of the first symbol.
- Two strings differing after the boundary can verify as the same password under legacy bcrypt.
- If the library is upgraded to a version that **throws errors** on >72-byte inputs without updating app logic, users may suddenly be unable to log in.
- If the application **automatically rehashes** the full submitted password into Argon2id after legacy bcrypt succeeds, it risks promoting an unverified suffix into the new secret.

**Remediation plan:**

1. Verify the exact bcrypt library's 72-byte, Unicode, and prefix/version behavior; build test vectors using **synthetic** data.
2. Stop creating new bcrypt hashes under ambiguous policies. For systems needing long passwords, adopt an appropriate new KDF such as Argon2id.
3. Classify legacy records; never infer legacy password lengths from hashes. Where full verification cannot be guaranteed, require a **password reset via a secure flow**.
4. Store algorithm/version metadata, migrate eligible records incrementally, cap the lifetime of the legacy algorithm, and monitor login failures.
5. Protect reset/login endpoints with MFA where appropriate, rate limiting, monitoring, and session controls; update user guidance against password reuse.

This scenario highlights how a **UI-layer character-count decision** can clash with a **cryptographic library's byte limit**. Password policy must reflect the real behavior of the entire data pipeline, not just a form's `maxlength` attribute.

## 12. Common Misconceptions and Checklist

### Misconceptions to avoid

**"bcrypt automatically supports arbitrarily long passwords."** Cannot be assumed. Many implementations have an effective 72-byte limit; some silently truncate, others throw errors.

**"72 characters means 72 bytes."** False for UTF-8 and many encodings. Controlled length must measure the **input bytes actually received by the library**.

**"Raising cost high enough gives bcrypt memory hardness like Argon2id."** No. bcrypt cost primarily increases compute work; it provides no large working-memory knob equivalent to Argon2id's `memory_cost`.

**"Different bcrypt hashes prove users chose different passwords."** No. Unique salts make hashes differ even when original passwords match.

**"To get past 72 bytes, just run SHA-256(password) then bcrypt."** Ad-hoc pre-hashing risks NUL-byte issues, encoding mismatches, compatibility breaks, and scheme-management bugs. Use a better-suited KDF or a vetted design.

**"Changing prefix `$2a$` to `$2b$` upgrades the hash."** No. Prefixes reflect historical implementation behavior; editing characters does not change the underlying computation.

**"Swapping bcrypt libraries requires no backward-compatibility testing."** False. You must test prefixes, Unicode rules, length limits, and legacy data cases.

**"Strong bcrypt cost removes the need for rate limiting or MFA."** False. Cost does not block credential stuffing or phishing, and can itself be abused to saturate server CPU.

### Implementer checklist

- [ ] bcrypt library is maintained, with exact version and **>72-byte input** behavior verified?
- [ ] Tested **UTF-8 bytes**, Unicode, NUL bytes, and prefix compatibility on legacy records?
- [ ] No undocumented silent truncation, trimming, or inconsistent password normalization?
- [ ] Every record has a library-generated unique random salt; verification uses stored salt and cost?
- [ ] Cost is measured on real hardware and load, with p95/p99, CPU, and concurrent verification limits monitored?
- [ ] Application avoids direct SHA-256/SHA-512 instead of bcrypt and avoids unvetted custom pre-hashing?
- [ ] Policy stores algorithm/version/metadata and defines a safe migration path to Argon2id when appropriate?
- [ ] Legacy accounts at risk of truncation are handled via controlled resets or migrations?
- [ ] Unique passwords, password managers, MFA/passkeys, rate limiting, TLS, and session management are supported?
- [ ] No plaintext passwords stored in databases, logs, analytics, or error/monitoring systems?

## 13. Self-Check Questions

1. Why can two 80-byte passwords differing in the last 8 bytes verify identically under a **silently truncating** bcrypt implementation?
2. With 19 `🔒` symbols, what is the total UTF-8 byte count? Does it fit within a 72-byte input limit?
3. How do `cost=12` and `cost=13` differ in relative workload? Why can't you infer absolute verification time from that ratio?
4. Why is a **high bcrypt cost** not equivalent to a **high Argon2id memory cost**?
5. In a string like `$2b$12$...`, what information does the library extract to verify without storing plaintext?
6. Why **must you never manually edit the prefix** of a legacy bcrypt hash as an upgrade?
7. When migrating from silently truncating bcrypt to Argon2id, why can rehashing the **entire** >72-byte candidate after one match be invalid from a verification standpoint?
8. Under what circumstances should you require a **password reset** instead of automatic rehashing on login?
9. What can bcrypt accomplish when a database leaks, and why are protections against credential stuffing, phishing, online brute force, and session hijacking still essential?

**Remember:** bcrypt is a salted, cost-adjustable password KDF capable of slowing offline guessing, yet **the 72-byte limit of many implementations**, lack of large tunable memory parameters, and historical compatibility quirks require careful handling. When maintaining bcrypt, verify input byte handling, library versions, cost, and real login load. When systems need long passwords, tunable memory hardness, and a long-term upgrade path, **Argon2id is usually a better choice**. Regardless of algorithm, you still need unique salts, hard-to-guess unique passwords, controlled hash upgrades, and login-flow defenses.
