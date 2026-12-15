# Constant-time comparison: timing-safe comparison when verifying passwords

**Constant-time comparison** (comparison whose timing does not depend on secret content) is the technique of comparing sensitive values—such as a password-derived value or an HMAC authentication tag—such that the execution path of the **comparison** does not exit early merely because two values differ at the first, middle, or last byte. It is a control that reduces information leakage via a **timing side-channel** — a side channel based on execution time.

Ordinary comparison code can return as soon as the first differing byte is encountered. If an adversary can ask the server to check many values and collect response times under sufficiently favorable conditions, small discrepancies can help reveal information about the value being compared. However, **using a constant-time function does not mean the entire login API runs in fixed time**: account lookup, reading KMS/pepper, running a password KDF, checking MFA, and creating a session can all introduce their own differences.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is storing and verifying passwords securely against offline guessing rather than using decryptable encryption in place of password hashing; understanding salts and work factors for Argon2id, bcrypt, scrypt, and PBKDF2; and protecting the login flow while upgrading hashes. This lesson belongs to the **Timing and constant-time** chapter and dives into **timing-safe comparison** and the boundaries of this control in real authentication systems.

## 1. Where does a timing side-channel come from?

Consider comparing two byte arrays:

~~~text
function equals(a, b):
    if length(a) != length(b):
        return false

    for i from 0 to length(a) - 1:
        if a[i] != b[i]:
            return false       # Stop immediately at the first differing position

    return true
~~~

When initial bytes differ, the loop can stop early. When more leading bytes match, it can run longer. This is called **early-exit comparison**. When the comparison runs on a secret value and an adversary can choose inputs to probe, execution time can depend on the **matching prefix** length.

~~~text
Secret value:   A7 52 9C 31 4F ...
Candidate 1:    00 11 22 33 44 ...  -> differs at byte 1
Candidate 2:    A7 00 22 33 44 ...  -> differs at byte 2
Candidate 3:    A7 52 00 33 44 ...  -> differs at byte 3
~~~

These byte examples only illustrate the principle; there is no guarantee that the difference is measurable over the Internet in every application. In practice, network noise, caches, the operating system, compilers, runtimes, and request limits can obscure or alter the signal. **Network noise should not be treated as a security control**: a proper application should avoid introducing unnecessary leakage channels from the start.

Common comparison operators—such as comparing text strings or byte arrays with `==`, `===`, or `memcmp`—carry no contract that execution time is independent of content. Moreover, compiler/JIT optimizations can change machine code across environments. Therefore, **never write a custom comparison and declare it constant-time merely based on the loop count visible in source code**.

## 2. What does constant-time mean precisely?

In the context of comparing a digest or authentication tag, a function is called **timing-safe** when the observable execution time or operation flow of the comparison is designed to be **independent of the secret byte values**, under defined input conditions and execution models.

This concept must be stated carefully:

- **It does not mean taking the exact same number of nanoseconds on every call.** Scheduling, caching, CPU frequency, and the execution environment can cause time to fluctuate.
- **It does not mean invariance to input length.** Many APIs only guarantee behavior for two strings of **equal length**; length or format checks may reject early.
- **It does not mean the entire authentication function or HTTP request is constant-time.** It only reduces leaks within the scope of the comparison operation.
- **It does not mean the secret value cannot leak through other channels.** Memory, logs, error messages, account state, and MFA flows still require protection.
- **It does not turn password hashing into encryption.** Verification computes/compares a value from a candidate password, rather than decrypting a hash to recover the original password.

In designing a fixed-length sensitive-data comparison function, a conceptual structure accumulates differences across every byte and decides true/false only at the end:

~~~text
function compareFixedLengthConceptually(a, b, PUBLIC_LENGTH):
    differences = 0
    for i from 0 to PUBLIC_LENGTH - 1:
        differences = differences OR (a[i] XOR b[i])
    return differences == 0
~~~

There is no “exit if differing at byte `i`” branch inside the loop. However, this snippet is **solely to understand the algorithm, not to be copied as a hand-rolled cryptographic primitive**. Languages, compilers/JITs, data types, access exceptions, and runtime models can break constant-time assumptions. Use APIs provided and evaluated by a cryptographic library for this job.

### Two distinct criteria

| Criterion | Question to answer | Example |
|---|---|---|
| **Protecting secret content inside the comparison** | Does timing change based on the first differing byte? | `hmac.compare_digest`, `crypto.timingSafeEqual` on valid inputs |
| **Protecting authentication behavior at the system level** | Does any branch reveal account existence, old/new hash, or MFA result? | Controlling error responses, rate limits, dummy verification, and timing tests |

A system needs both, though their remedies and assurance levels differ.

## 3. Which data comparisons need to be timing-safe?

Not every comparison in a program carries the same risk. Appropriateness depends on whether the value must remain secret and whether an adversary can generate queries probing many candidates.

| Value being compared | Risk if comparison exits early | Appropriate approach |
|---|---|---|
| **Password-derived digest** at the verify layer | Can create a digest leak channel in some custom-comparison designs | Prefer the password-hashing library's verify API; if forced to compare KDF output manually, use a constant-time API properly |
| **HMAC authentication tag** | Risk of prefix tag leakage when an adversary actively sends trial tags | Use a MAC verification / timing-safe comparison API |
| **Random token or value derived from a secret token** | Can reveal prefixes if comparing a secret token directly | Depending on the protocol, use timing-safe comparison or a dedicated token verification API |
| **Digital signature** | Manual byte comparison does not replace signature verification | Use a `verify signature` API with the right algorithm, key, and format |
| **OTP/MFA code** | Some comparison methods may create a leak channel, though attempt controls remain vital | Use a proper MFA library, attempt limits, replay prevention, and safe comparison |
| **Algorithm name, status code, or public identifier** | Usually no need to hide individual bytes under a secret model | Validate correctness and access permissions; do not force every public-data comparison to be constant-time |

**Core focus of password verification:** developers should not take two hash strings and use ordinary string comparison. With bcrypt, Argon2id, scrypt, or PBKDF2, you must first ensure **proper verification using the stored salt and parameters**. Optimizing the final comparison only makes sense if the entire derivation is performed correctly.

## 4. Password KDF verify APIs and constant-time comparison

In password storage, there are two logical steps:

~~~text
1. Derive result from candidate password
   candidateDigest = PasswordKDF(
       password = submittedPassword,
       salt = storedSalt,
       params = storedParams
   )

2. Decide whether it matches
   valid = secureCompare(candidateDigest, storedDigest)
~~~

With high-level libraries, both steps are typically bundled into one API:

~~~text
valid = passwordHasher.verify(storedEncodedHash, submittedPassword)
~~~

**Use the verify/compare API provided by the library**, rather than manually parsing strings, re-running the KDF, and comparing digests unless truly necessary. Libraries must be carefully chosen, versioned, and tested; never automatically assume every library named `verify` has been audited for constant-time behavior on every platform.

### bcrypt example

A bcrypt string typically packs prefix, cost, salt, and result in the same format, such as:

~~~text
$2b$12$<22-char-salt><31-char-result>
~~~

On login, `bcrypt.compare(password, storedHash)` (or the equivalent API) reads the salt/cost **of the old record**. Calling `bcrypt.hash(password, cost)` again to generate a hash with a new salt and comparing strings will usually fail even if the password is correct. That is a **verification logic bug**, not merely a timing bug.

bcrypt also has a **72-byte** input limit in many implementations; Unicode can take multiple bytes per character. Clear encoding and compatibility policies are required to avoid silent password truncation.

### Argon2id, scrypt, and PBKDF2 examples

Argon2id commonly uses a PHC string containing m/t/p, salt, and digest. scrypt stores N/r/p; PBKDF2-HMAC stores the PRF, iterations, salt, and output length. Verification must use the **parameters from the stored record**—after checking that they fall within safe bounds—rather than replacing them with the parameters of the newest hash.

If using a low-level derivation API for PBKDF2, the system must recompute the exact derived key and compare the result using a timing-safe primitive. This **does not** permit storing `SHA256(password)` instead of PBKDF2: SHA-256 is too fast to protect human passwords against offline guessing, even when the final digest comparison is timing-safe.

| Component | What does it protect? | What does it NOT solve? |
|---|---|---|
| Unique salt | Reduces computation reuse across hashes | Does not hide passwords, does not increase password entropy |
| Work factor / memory hardness | Makes each offline guess cost work/resources | Does not directly block online password-guessing API requests |
| Timing-safe comparison | Reduces timing dependence on **secret bytes in the comparison step** | Does not hide total time for DB lookup, KDF, KMS, or MFA |
| Rate limiting and monitoring | Reduces online attempt counts, controls abuse/DoS | Does not limit adversaries guessing against a database dump |
| MFA and session controls | Reduces account takeover risk after a password is known | Does not replace a password KDF or timing handling at the comparison step |

## 5. Checking length and format: a commonly misunderstood scenario

Many timing-safe comparison APIs take two byte sequences **of equal length**. For example, Node.js `crypto.timingSafeEqual` throws an error if the two buffer lengths differ; Python `hmac.compare_digest` is designed to avoid early-exit content comparisons, but type or length differences can still affect timing.

For an authentication tag or password-KDF digest with a **public, fixed** length, length/format can be checked **before** calling the comparison primitive:

~~~text
if publicFormatInvalid(input) or
   length(input) != REQUIRED_PUBLIC_TAG_LENGTH:
    reject

valid = timingSafeCompare(
    decodedSuppliedTag,
    recomputedExpectedTag
)
~~~

This is not a guarantee that “every input case runs in equal time”. Invalid formats may be rejected early; that is acceptable if that length/format **is not secret information to be hidden** under the protocol. If the secret's length itself must be protected, the problem is more complex: it requires a specially designed protocol and comparison structure rather than merely adding a `timingSafeEqual` call.

### Mistakes with mismatched input types

If one side is a UTF-8 string and the other is Base64-decoded bytes, normalize to **a single byte convention** before comparing. Never use `str(a) == str(b)`, convert numbers to strings, or apply `lowercase` or `trim` to digests/tags “for convenience”.

For hex or Base64, bound string size, validate allowed characters, decode strictly, check byte length, and only then compare. Some default decoders accept non-canonical encodings; if the protocol requires canonical encoding, check it explicitly. Still, do not return differing errors that reveal **account status** on the same authentication endpoint.

## 6. Python practice: PBKDF2-HMAC and compare_digest

The following example illustrates when an application **must use a low-level PBKDF2 API** because the storage format is system-managed. It uses `hashlib.pbkdf2_hmac` for derivation and `hmac.compare_digest` to compare equal-length bytes.

~~~python
import hashlib
import hmac

# Illustrative versioned configuration for this lesson only.
# Choose production values based on current policy and benchmarks.
ALLOWED_ITERATIONS = {600_000, 900_000}
DK_LENGTH = 32
SALT_LENGTH = 16

def verify_pbkdf2_sha256(password: str, record: dict) -> bool:
    if not isinstance(password, str):
        return False

    if record.get("algorithm") != "pbkdf2-hmac-sha256":
        raise ValueError("Unsupported stored credential format")

    iterations = record.get("iterations")
    salt = record.get("salt_bytes")
    expected = record.get("digest_bytes")

    if type(iterations) is not int or iterations not in ALLOWED_ITERATIONS:
        raise ValueError("Stored cost is not allowed")
    if not isinstance(salt, bytes) or len(salt) != SALT_LENGTH:
        raise ValueError("Invalid stored salt")
    if not isinstance(expected, bytes) or len(expected) != DK_LENGTH:
        raise ValueError("Invalid stored digest")

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=DK_LENGTH,
    )
    return hmac.compare_digest(candidate, expected)
~~~

The values `600_000` and `900_000` are **configuration examples**, not current recommendations. Applications with multiple hash generations need an allowlist and tested compatibility policies, while bounding concurrent KDF calls. The `salt_bytes` and `digest_bytes` fields in the example are assumed to be **safely decoded** from the record; JSON/Base64 reading and account checks are omitted here.

Things the example does **not** solve on its own:

- Database hash errors must be handled safely, logged as metrics without secrets, and never create a successful login path.
- `compare_digest` reduces leaks based on **byte content during comparison**, but does not make `pbkdf2_hmac` or database access take the exact same time for every request.
- If an account does not exist, or has an old low-iteration hash, a consistent response strategy and separate timing evaluation are needed.
- Prefer a high-level password-hashing library with hash/verify/rehash APIs whenever it meets system requirements.

## 7. Node.js practice: timingSafeEqual under the right conditions

For fixed 32-byte HMACs/tags, Node.js provides `crypto.timingSafeEqual(a, b)`. This API requires two equal-length byte buffers; otherwise, it throws an error. Example:

~~~javascript
import { timingSafeEqual } from "node:crypto";

// Illustrates comparing a protocol-defined 32-byte SHA-256 tag only.
// 'expectedTag' must be recomputed via a trusted keyed authentication mechanism.
function verifyFixedLengthTag(suppliedHex, expectedTag) {
  if (!Buffer.isBuffer(expectedTag) || expectedTag.length !== 32) {
    throw new Error("Invalid internal tag configuration");
  }

  if (typeof suppliedHex !== "string" ||
      !/^[0-9a-fA-F]{64}$/.test(suppliedHex)) {
    return false;             // Invalid public format/tag length.
  }

  const supplied = Buffer.from(suppliedHex, "hex");
  if (supplied.length !== expectedTag.length) {
    return false;             // Defensive check to avoid API exception.
  }

  return timingSafeEqual(supplied, expectedTag);
}
~~~

Here the tag is treated as a value with a **fixed protocol size**, and `hex` decoding runs after confirming 64 valid characters. Do not use this example to replace password-KDF verification with `timingSafeEqual(Buffer.from(password), Buffer.from(storedPassword))`: **passwords must not be stored in plaintext**, and two password strings are not properly derived digests.

Node.js also states explicitly that using `timingSafeEqual` does not automatically make **surrounding code** timing-safe. For example, an `if(accountNotFound) return false` branch before running the KDF, or calling KMS only for existing accounts, can still produce observable timing differences.

### Why should you not write a “constant-time comparison” in JavaScript?

Even an XOR loop traversing every byte can be transformed by the JIT optimizer, introducing differences in allocation, bounds checks, type conversions, or garbage collection. Native libraries and dedicated cryptographic primitives can offer stronger contracts. **Prefer evaluated APIs**, and do not rely on a handful of benchmarks to prove self-written JavaScript is timing-secure.

## 8. Non-existent account case: constant-time compare is not enough

Suppose a system does:

~~~text
if account does not exist:
    return "Invalid login credentials"

valid = argon2id.verify(account.passwordHash, submittedPassword)
if not valid:
    return "Invalid login credentials"
~~~

The messages match, yet the non-existent branch **does not run Argon2id**. If the timing gap is clear enough, an adversary can gather signals about account existence (*account enumeration*). The final digest comparison can be completely timing-safe while **the overall endpoint still leaks**.

### A model to reduce the discrepancy

One strategy is using a **dummy credential** with a valid format and cost for the account-not-found branch:

~~~text
account = loadAccount(identifier)

if account exists:
    hashForVerification = account.passwordHash
else:
    hashForVerification = approvedDummyHash

valid = passwordHasher.verify(
    hashForVerification,
    submittedPassword
)

if not account exists or not valid:
    return genericAuthenticationFailure()
~~~

Using a dummy credential must respect resource limits:

1. The dummy hash is securely generated and managed, with configuration/cost allowed by policy; it must never be a client-supplied hash.
2. Verify call rates must still be limited; if an attacker submits non-existent emails en masse, they can force the server to run expensive KDFs.
3. When the database holds multiple hash versions with different costs, a single dummy hash **does not make every branch equal**. Migration policies and actual timing results must be evaluated.
4. Messages, HTTP status codes, redirects, cookies, notification emails, and other checks must also be reviewed, not just latency.
5. If an account exists but is locked or unactivated, the response path can also leak information; this requires an appropriate risk model and UX.

Reducing account enumeration is a system-behavior goal, not a claim of **absolute constant-time** for every request.

## 9. KDF timing and differences between old/new records

A system may contain:

~~~text
Account A: bcrypt cost = 10
Account B: bcrypt cost = 13
Account C: Argon2id m=..., t=..., p=...
Account D: PBKDF2-HMAC iterations = ...
~~~

Proper verification **must use the parameters of the stored record**. If you raise the new cost and try to verify an old hash with the new cost, the right password will fail. However, that also means latency can vary substantially across records, even when final comparisons are timing-safe.

The system should:

- Have a clear versioned format and an algorithm/cost allowlist to prevent anomalous records from causing a DoS.
- Accept that algorithms have different costs during transition periods, while assessing enumeration risk under the threat model.
- Rehash from the **just-verified valid password**, using a new salt and current policy, once authentication conditions are met.
- Use conditional updates so rehashing does not overwrite a password changed concurrently by another request.
- For accounts that do not log in, have a transition or password-reset policy; never “decrypt” hashes for bulk conversion.

### Timing comparison does not replace work factor

A timing-safe function can return true/false without leaking a digest prefix, yet if a system stores unsalted `SHA256(password)`, an adversary with a database copy can still guess passwords using massive volumes of fast SHA-256 evaluations. **Constant-time comparison does not make a password hash slower and cannot fix a weak password storage scheme.**

Argon2id, bcrypt, scrypt, and PBKDF2-HMAC with proper salt/cost address **offline guessing resistance**. Timing-safe comparison addresses a specific class of **comparison-based leaks**. These are independent and complementary requirements.

## 10. Timing leaks outside the comparison

The following execution branches generally sit **outside** what `compare_digest` or `timingSafeEqual` can protect:

| Source of difference | Signal potentially leaked | Consideration |
|---|---|---|
| Account lookup by email/username | Account presence/absence; differing cache paths | Generic responses, query timing checks, rate limits |
| Locked account check before verify | Account status or lockout state | Safe response design and availability checks |
| Legacy SHA-256 vs. Argon2id hash | Credential type/age, potentially identifying accounts | Rehash roadmap, dummy model, and multi-branch measurement |
| Fetching pepper from KMS for only some accounts | I/O differences and operational errors | Policy-based secret management and latency evaluation |
| MFA enabled only for specific accounts | Account existence, MFA policy, or login state | Safe challenge state; do not issue session before all factors pass |
| Logging or email notifications on failed login | Divergent error branches, side-task differences | Controlled asynchronous processing without leaking details |
| Long inputs or differing Unicode encodings | Parse/validation and byte-conversion timing | Clear length limits / canonicalization rules |
| CPU/RAM contention for KDF | High latency, timeouts, memory pressure | Concurrency limits, bounded queues, and benchmarks |
| Corrupted hash errors or disallowed parameters | Different responses, exceptions, resource abuse | Validate format/cost, fail closed, never log secrets |

Do not resolve these sources by **sleeping for a fixed duration** and declaring the API constant-time. Sleeping usually fails to produce truly uniform timing, can be abused for DoS, and does not remove underlying differences. More effective measures are **standardizing necessary behavior, limiting guessing attempts, minimizing info returned to clients, and testing on real systems**.

## 11. Impact of online vs. offline attacks

Both models must be evaluated separately:

### Online attacks

An attacker sends many requests to the verification API. They can observe status codes, timing, MFA states, and account lockout signals. KDF computation happens on the **server**.

Defenses include account- and risk-based rate limiting, managing concurrent KDF operations, consistent error messages, MFA, and safe digest/tag comparison. If dummy verification is used, it must be accounted for in the CPU/RAM budget.

### Offline attacks

An attacker has already obtained hashes and salts from the database and can test candidates on their own hardware. They **do not need to measure endpoint timing** to try many passwords. Using constant-time compare in the API will not meaningfully slow them down.

Core defenses are **hard-to-guess passwords, unique random salts, and appropriate work factors**, preferring a memory-hard KDF like Argon2id where the platform allows. A pepper can add a server-side secret layer if managed separately; it does not replace salt or the KDF.

### Special case: high-entropy secrets

For random tokens with sufficient entropy, designs may store a digest or HMAC to verify without storing the plaintext token. This model differs from human-chosen passwords; one cannot justify applying SHA-256 directly to human passwords just because fast hashing works for a **strong random token**.

## 12. How to test timing-safety practically

Testing should be split into two parts:

**Part 1 — Auditing design and APIs used**

- Ensure production code actually uses the password KDF library's `verify`, or a timing-safe comparison primitive when handling tags/digests at a low level.
- Confirm inputs have the right types, encodings, lengths, and algorithm/cost ranges.
- Ensure there is no `return false` based on a **matching prefix of a secret digest** in custom code.
- Review runtime/library documentation on guarantees and limits; control dependency versions.

**Part 2 — Testing behavior across the whole endpoint**

- Measure branches for correct password, wrong password, non-existent account, locked account, old/new hash, malformed hash, and pending MFA.
- Record p50/p95/p99 percentiles, KDF counts, CPU/RAM, throughput, and load limits; never rely on a single millisecond measurement.
- Compare external responses: HTTP status, body, headers, cookies, redirects, and error messages.
- Use a staging environment close to production to avoid misleading conclusions from a laptop or debug setup. Background noise and load must be accounted for.
- Do not claim “constant-time proven” merely because two histograms look similar; measurement tests have statistical limits and do not replace source/primitive analysis.

### Recommended test matrix

| Test case | What to verify |
|---|---|
| Equal-length valid and invalid digests/tags | Comparison API works accurately; no hand-written early-exit on sensitive data |
| Mismatch at first, middle, and last byte | No content-dependent early-exit branch in application-controlled code |
| Wrong tag length or encoding | Safely rejected without unhandled exceptions; public format evaluated |
| Corrupted password hash | No session issued; anomalous cost values cannot cause overload |
| Correct/wrong password with Argon2id/bcrypt/scrypt/PBKDF2 | Uses stored salt and parameters; does not generate a new salt on verify |
| Non-existent account vs. account with wrong password | Error body does not enumerate accounts; timing measured under threat model |
| Low-cost legacy record vs. high-cost new record | Migration policy and timing discrepancy controls exist |
| KMS/pepper unavailable | Fails closed; does not drop secret layer to allow login |
| Login with incomplete MFA | Full-privilege session not issued even if password is correct |
| Concurrent requests and high load | Rate limit/KDF queue bounds CPU/RAM; does not silently lower cost |
| Password change racing with rehash | Does not overwrite newer credential; handles CAS/version properly |
| Audit of logs and telemetry | No plaintext passwords, peppers, tokens, or unnecessary sensitive full digests |

**Note on microbenchmarks:** Benchmarking a comparison function on a developer machine does not prove guarantees across every CPU/JIT/compiler. When security requirements are high, evaluate the primitive and compilation toolchain used, potentially combining side-channel analysis tools with statistical testing in an appropriate environment.

## 13. Case exercises

### Scenario A — Same error message, different timing

An application returns `"Invalid login credentials"` for both non-existent emails and wrong passwords. However, non-existent accounts are rejected immediately, while real accounts run Argon2id.

**Analysis:** The final comparison may be timing-safe, yet total endpoint time still differs. Add rate limiting, evaluate enumeration feasibility, and consider a valid dummy credential with resource limits. Identical error text is necessary but not sufficient.

### Scenario B — Using `timingSafeEqual` with two Buffers of different lengths

A developer calls `timingSafeEqual(Buffer.from(userTag, "hex"), expectedTag)` without validating the tag format. Requests with different lengths trigger exceptions.

**Analysis:** Validate data type, encoding, and public length before comparing; only call `timingSafeEqual` with two valid equal-length Buffers. Handle errors without exposing internal details. This is not a reason to write a custom comparison loop.

### Scenario C — Using `===` to compare two bcrypt hash strings

During login, the server hashes the entered password with bcrypt using a new salt, then uses `===` against the stored hash.

**Analysis:** First and foremost, this is a **broken verification logic error**: two hashes using different salts usually do not match. Call `bcrypt.compare(password, storedHash)`; the library extracts the old salt/cost and handles comparison as designed.

### Scenario D — Swapping compare to protect an unsalted database

An application stores unsalted `SHA256(password)`. The engineering team replaces `==` with `compare_digest` and concludes the system is protected against offline password guessing.

**Analysis:** Timing-safe comparison does not change how cheap offline SHA-256 evaluations are. Migrate to a dedicated KDF (often Argon2id where suitable) with unique salts and benchmarked costs, along with a rehash/password-reset plan.

### Scenario E — Protecting timing with a sleep call

A team adds `sleep(200ms)` to every failed login.

**Analysis:** Sleep does not eliminate differences from DB/KDF/pepper or status codes, and it can tie up waiting requests and enable DoS. Reduce information-leaking branches, limit request rates, and test; if risk-based latency throttling is used, it must be part of an anti-abuse policy rather than advertised as making the entire system constant-time.

### Scenario F — Raising cost creates a new discrepancy

A team raises the Argon2id cost for new accounts; older accounts must still verify with the old cost, causing latency to diverge.

**Analysis:** You cannot verify an old record with new parameters before rehashing. Support legacy records safely, rehash from the verified password with a new salt, and assess timing signals alongside a deprecation plan for old hashes.

## 14. Pre-deployment checklist

- [ ] Distinguish **constant-time comparison of a sensitive value** from **the timing of the entire authentication API**.
- [ ] Avoid early-exit or ordinary string comparisons for security-sensitive authentication tags/digests; prefer timing-safe APIs.
- [ ] Password verification uses a vetted KDF's `verify/compare` API, never re-hashing with a new salt or decrypting hashes.
- [ ] When using low-level primitives, validate type and public byte length before comparison; do not ignore format errors/exceptions.
- [ ] Understand the limits of Python's `hmac.compare_digest` and Node.js's `crypto.timingSafeEqual` in the actual language/runtime.
- [ ] Enforce unique salts, benchmarked Argon2id/bcrypt/scrypt/PBKDF2 costs, encoding policies, and appropriate input limits.
- [ ] Validate the algorithm/version allowlist and cost bounds before processing a stored hash.
- [ ] Assessed non-existent account, locked/disabled, legacy hash, and KMS/MFA discrepancy branches.
- [ ] Enforced generic error messages, rate limits, concurrent KDF limits, and anti-account-enumeration/DoS policies.
- [ ] Do not issue full-privilege sessions before MFA and account status checks complete.
- [ ] Implemented rehashing after successful verification, new salts, CAS/credential versioning, and a legacy-hash retirement path.
- [ ] Added unit and integration/load tests covering error bodies, timing, concurrency, Unicode, malformed records, and secret-free logging.

**Conclusion:** Constant-time comparison helps restrict **comparison time from depending on how many secret bytes match**, though its protection lies primarily in the comparison operation itself. In password hashing, use the verification API of Argon2id, bcrypt, scrypt, or PBKDF2-HMAC with the stored hash's salt and work factor instead of comparing strings manually. To stay safe against both offline guessing and online timing exploitation, a system also needs a **KDF with an appropriate cost, unique salts, non-enumerating login responses, rate limits, MFA, CPU/RAM controls, and a hash upgrade plan**. A sound comparison is essential in the right place, but it cannot substitute for secure system-level authentication design.
