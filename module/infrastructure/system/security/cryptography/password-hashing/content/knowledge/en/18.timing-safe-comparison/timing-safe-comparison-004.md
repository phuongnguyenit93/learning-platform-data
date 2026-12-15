# Early exit

**Early exit** is an approach where an algorithm or program branch **terminates as soon as it has enough information to return a result**, instead of completing the entire intended workload. In ordinary code, early exit saves CPU and reduces latency. However, when handling authentication data, certain forms of early exit can cause **execution time to depend on a secret** or allow outsiders to infer **account status**.

This lesson belongs to the **Timing and constant-time** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The focus is on early exit when **comparing hashes, MACs, or tokens**, distinguishing it from early-exit branches in the login flow, and applying proper password verification APIs. This builds on using **Argon2id, bcrypt, scrypt, PBKDF2**, unique salts, cost parameters, hash upgrades, and controlling offline/online guessing. A password hash is a value used for **verification**, not an encrypted password meant to be decrypted back.

> **Keep in mind from the start:** not every early `return` is a security bug. What matters is whether the **early-exit condition depends on secret data or sensitive state**, and whether an adversary can **observe the difference reliably enough**. Remediation must be guided by a threat model rather than blindly hunting down and deleting every `return` statement.

## 1. What is early exit in byte comparison?

Suppose a program needs to check whether two byte sequences of length `n` are equal. A straightforward implementation:

```python
# ANTI-PATTERN: do not use to compare secret authentication values.
def equal_with_early_exit(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    for left, right in zip(a, b):
        if left != right:
            return False  # Exit immediately at the first differing byte.

    return True
```

If the two byte sequences differ at the very first byte, the loop performs only one comparison. If they match across the first 31 bytes and differ at the last byte of a 32-byte value, the loop must perform all 32 comparisons.

```text
Expected value:   [A0] [B1] [C2] [D3] [E4] ... [Z9]

Candidate 1:      [FF] [B1] [C2] [D3] [E4] ... [Z9]
                   ^
                   differs at first byte -> can exit early

Candidate 2:      [A0] [B1] [C2] [D3] [FF] ... [Z9]
                                       ^
                                       runs longer before mismatch
```

The bytes shown here are purely illustrative symbols. The key point is that the comparison function's **execution path** changes according to the **position of the first mismatch**. If an adversary can control the candidate and measure time accurately enough, this forms a **timing side channel**.

### Intuitive formula

With `k` as the number of matching leading bytes and `n` as the total length:

\[
\text{comparisons in the example}\approx\min(k+1,n).
\]

Actual time is **not simply the count multiplied by a fixed constant**: CPU, compiler, runtime, caches, background processes, and measurement resolution all affect it. Nonetheless, if the amount of work varies **systematically with secret data**, that is a sign worth investigating.

## 2. When can early exit leak information?

A timing side channel requires both a **source of discrepancy** and **observability**. Simply having `return False` does not mean an attacker can read secrets.

| Factor | Question to evaluate | Example |
| --- | --- | --- |
| **Secret-dependent condition** | Does the exit branch change based on bytes or prefix of a protected value? | Comparing expected MAC against externally supplied MAC |
| **Who controls the candidate?** | Can the adversary choose the comparison input and probe repeatedly? | Client-submitted token or authentication tag |
| **Observability** | Can processing time be measured locally, co-located, or over the network? | Measuring latency across many requests with statistics |
| **Measurement noise** | Do KDF, network, CPU scheduling, caches, or queues mask the signal? | Multi-layer HTTP processing with variable latency |
| **Access limits** | Do rate limits, quotas, or abuse controls restrict the number of trials? | Endpoint permitting only finite verification attempts |
| **Information value** | Does learning partial data enable forgery or takeover? | Individual bytes of an authentication tag exposed via faulty comparison |

For **client-supplied MACs or tokens**, an early-exit byte comparison can be more dangerous because the adversary can **select candidate bytes** quite directly. For **KDF password hashes**, the output being compared is **computed from the candidate password via a cryptographic function**, not an arbitrary byte sequence whose individual positions the attacker picks directly. Salted, high-cost KDFs also create much larger timing differences than comparing a few bytes.

Accordingly, **one should not claim that an early-exit loop in KDF comparison automatically lets an attacker recover a password character-by-character over the network**. Exploitability depends on architecture and input control. Even so, since safe comparison APIs exist, **avoiding secret-dependent comparison timing** remains sound implementation practice and prevents bugs if the same helper gets reused for MACs/tokens under a different threat model.

## 3. How much does constant-time comparison fix?

A **constant-time comparison** in this context tries to keep the **execution path and workload independent of the byte values being compared** for well-formed inputs of controlled length.

Instead of stopping at the first mismatch, a comparison can process the entire fixed byte sequence and aggregate differences at the end. The code below illustrates the **idea**, not a safe cryptographic library to use yourself in production:

```python
# ILLUSTRATIVE ONLY, DO NOT USE IN PLACE OF A LIBRARY API.
def conceptual_full_scan(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    difference = 0
    for left, right in zip(a, b):
        difference |= left ^ right

    return difference == 0
```

At the source-code level, this loop does not `return` when encountering a mismatch. **However, hand-written Python code does not guarantee constant-time at the machine level**: the interpreter, data types, object allocations, and runtime optimizations can create differences. Even in compiled languages, compilers can optimize code in ways that require verification.

**Best practice:** use library-provided primitives, such as `hmac.compare_digest()` in Python, or the verification API of a maintained KDF/framework. Never declare code “constant-time” just because it lacks a `break`.

### “Constant-time” does not mean the whole request takes one exact duration

In practice, most comparison API guarantees apply only to the **comparison portion** when inputs have proper types and lengths. Other steps can still vary:

- Querying the database for whether a record exists.
- Parsing the hash and checking format/version.
- Running Argon2id, scrypt, bcrypt, or PBKDF2 with differing historical costs.
- Handling retries, caches, queues, MFA, lock status, and session policies.
- Network transmission and external service responses.

Therefore, saying “we use `compare_digest` so our login endpoint is constant-time” is a **scope-error conclusion**.

## 4. Python: using `hmac.compare_digest()` instead of early-exit loops

When you **genuinely must compare derived bytes manually** (e.g., an application using low-level `hashlib.pbkdf2_hmac` or `hashlib.scrypt`), Python's option is:

```python
import hmac


def safe_compare_derived_keys(actual: bytes, expected: bytes) -> bool:
    if not isinstance(actual, bytes) or not isinstance(expected, bytes):
        return False

    # Assumes the record was already validated for format and length.
    return hmac.compare_digest(actual, expected)
```

`compare_digest()` is designed to reduce timing leaks **based on content values** compared to an early-exit loop. However, the API documentation notes that **mismatched types and lengths** can affect timing or outcomes; do not treat it as a tool to conceal all information about input size.

For password hashes, the application typically already knows the **expected output length** (such as a 32-byte derived key). Validate metadata and length **before allocating or computing the KDF**, never letting the client arbitrarily specify length, iteration count, or RAM amount:

```python
import hmac


def verify_fixed_length_key(actual: bytes, expected: bytes) -> bool:
    # Case where data has a fixed public size in the protocol.
    if len(actual) != 32 or len(expected) != 32:
        return False
    return hmac.compare_digest(actual, expected)
```

Here, rejecting **wrong-length** values early does not leak secret bytes inside two fixed-length values, provided length **is not considered secret** in the protocol. This is an example showing **not every early exit needs to be removed**.

Do not log `actual`/`expected` bytes, candidate passwords, or full hash strings to “debug why they did not match”; that data becomes an independent source of leaks unrelated to timing.

## 5. Proper hash comparison: reuse the stored salt and cost

Before discussing timing, ensure **correct verification protocol**. With a password KDF:

\[
H_{\mathrm{saved}}=\mathrm{KDF}(P,S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

\[
H_{\mathrm{candidate}}
=\mathrm{KDF}(P',S_{\mathrm{saved}},C_{\mathrm{saved}}).
\]

The parameters `S_saved` and `C_saved` must come from the **password record**, not be generated anew on each login. If you call `hash(P')` and the library generates a fresh salt by default, the two hash strings will usually differ even when `P'=P`. That is a **verification logic bug**, completely distinct from an early-exit bug.

```text
Right:
  record = {algorithm, version, salt_saved, params_saved, hash_saved}
  verify(candidate_password, record) -> True / False

Wrong:
  new_record = hash(candidate_password)  # Generates a new salt.
  compare(new_record, stored_record)      # Usually fails.
```

Therefore, **prefer the dedicated library's verifier**:

| KDF | Preferred verification method | Points to note |
| --- | --- | --- |
| **Argon2id** | `PasswordHasher.verify(encoded_hash, password)` (e.g., `argon2-cffi`) | Library parses salt, version, and `m/t/p` from the hash string |
| **bcrypt** | `bcrypt.checkpw(password_bytes, hash_bytes)` | Reads salt/cost from record; handle the **72-byte** limit of many implementations |
| **scrypt** | Framework verifier or `hashlib.scrypt` + `compare_digest` | Exact `N/r/p`, salt, length, and RAM budget |
| **PBKDF2** | Framework verifier or `hashlib.pbkdf2_hmac` + `compare_digest` | Exact PRF, iterations, salt, and output length |

Do not adopt a homegrown formula like `SHA256(salt + password)` followed by string comparison in place of a password KDF. Unique salts curb cross-record computation sharing, while Argon2id/scrypt/bcrypt/PBKDF2 with suitable parameters make offline guessing expensive.

Salts for new records must be generated with a **CSPRNG** (cryptographically secure pseudorandom number generator), not derived from timestamps, usernames, or a shared constant. When verifying, always reuse the stored salt; this requirement is independent of safe byte comparison.

## 6. Argon2id example: the verifier already handles comparison

Python example using `argon2-cffi` with an **illustrative** configuration, not default production settings for every server:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB working memory
    time_cost=3,        # Number of passes, not seconds
    parallelism=1,
)


def register_password(password: str) -> str:
    # Library automatically generates a new random salt for the record.
    return hasher.hash(password)


def check_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        # Application must record technical errors safely without leaking hashes/traces.
        return False


record = register_password("example-only-not-a-real-password")
assert check_password(record, "example-only-not-a-real-password")
assert not check_password(record, "incorrect-password")
```

In this example, the application **does not manually compare hash bytes with `==`**. `verify()` handles the hash format, salt, cost, and library comparison. Remaining responsibilities still belong to the application: traffic control, account status, MFA, sessions, data errors, and hash upgrades.

If using legacy KDF versions or other algorithms, **do not force them through a verifier that only supports Argon2id**. Route records by metadata and use the matching verifier; rehash to the new policy only after the password has been verified valid.

### Why not “guarantee constant-time” by adding `sleep`?

A flawed idea is measuring each check and calling `sleep` up to 200 ms. This approach fails to eliminate all differences:

- Processing time can **exceed** the threshold under heavy load.
- Sleeping threads can introduce further variance from the scheduler and queues.
- Other request branches can still leak via metadata, caches, responses, or errors.
- Attackers can flood requests to exhaust connections or resources.

Do not use fixed delays as a **substitute** for proper verifiers and safe comparison APIs. If uniform response pacing is required, it must be a measured, evaluated part of the overall authentication design.

## 7. Early exit at the login flow level: non-existent accounts

Another kind of early exit unrelated to byte-comparing hashes:

```python
# ANTI-PATTERN at the login flow level if enumeration has not been evaluated.
def login_naive(username, candidate):
    account = database.find_user(username)
    if account is None:
        return False  # Skips running the password KDF.

    return password_verifier.verify(account.password_hash, candidate)
```

The two branches have different timing characteristics:

- **Username does not exist:** only queries the database and returns.
- **Username exists, wrong password:** queries the database **and runs the KDF**, which can consume significant CPU/RAM.

An adversary does not need the real password to observe the difference between the two account classes if the endpoint gives enough signal. This is an **account enumeration** risk, not a “compare first byte” risk.

### What is a dummy hash?

Some systems handle non-existent accounts by verifying the candidate against a **fixed but valid dummy hash record**, bringing the KDF workload of both paths closer together. This is a **discrepancy-reduction technique**, not a sufficient condition to prove the entire HTTP request is constant-time:

```text
If account exists:
    verify candidate against real password record

If account does not exist:
    verify candidate against dummy record with matching parameters

Both:
    if authentication conditions fail -> generic error
```

**Operational warning:** dummy verification also consumes RAM/CPU. If the system runs a 64 MiB Argon2id operation for every random username without rate limiting and concurrency caps, an adversary can cause a **denial of service**. Legacy records with differing costs also prevent paths from being strictly equal.

Weigh account enumeration risks, leaks via other endpoints, CPU/RAM budgets, and concurrent request volume. Combine **generic error messages, rate controls, bot detection, and timing tests** to choose a sensible enumeration mitigation. Never turn timing-leak reduction into a new resource-exhaustion vulnerability.

## 8. Early exit when validating input data: what should stay?

Authentication handlers still need to **reject invalid data**: never run a KDF on corrupted records or unbounded parameters.

| Early-exit branch | Can it be reasonable? | Conditions to understand |
| --- | --- | --- |
| Oversized request, syntax error, missing required fields | **Yes** | Public format info; saves resources and prevents DoS |
| Salt/hash not matching schema length | **Yes** | Log internal error safely; avoid exposing sensitive metadata externally |
| `iterations`, `memory_cost`, or `dkLen` above cap | **Yes, should fail closed** | Never run a KDF with arbitrary costs from client/corrupted record |
| Comparing secret MAC, exiting on first wrong byte | **Should not** | Use a comparison designed to resist content-based leaks |
| Exiting early when username does not exist | **Needs evaluation** | Can leak account existence via timing/responses |
| Wrong password from library verifier, no session issued | **Right** | Must halt auth flow; do not “continue just to fill time” and grant access |
| Disabled account, access denied | **Right per policy** | However, specific reasons/responses may expose account state |

**“Fail closed”** means that when an error or invalid data occurs, the system **does not grant access**. Never bypass rejection checks, fall back to fast SHA-256, or accept an unparseable record just to equalize timing.

### Byte and length checks

In a protocol with a **fixed, public tag length**, rejecting wrong-length inputs normally does not leak the tag's secret value. Even so, if the **length of a secret itself** is sensitive information, the design must account for that leak channel too.

For bcrypt, passwords exceeding **72 bytes** may be silently truncated in some legacy implementations or rejected in newer ones. Early-rejection policies prior to verify must account for **legacy record compatibility**; never silently change how passwords are interpreted and lock users out.

## 9. PBKDF2 practice: separating validation, derivation, and comparison

This Python example shows how a PBKDF2 record requires the **same salt, iterations, PRF, and output length** during verification. Here, early exit on invalid records is used to **bound resources**, while byte-content comparison uses `hmac.compare_digest()`.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha256"
SALT_LEN = 16
DK_LEN = 32
EXAMPLE_ITERATIONS = 600_000  # Illustrative; benchmark before production.
MAX_ITERATIONS = 2_000_000    # Illustrative cap, not a universal standard.
MIN_ITERATIONS = 100_000    # Example demonstrating metadata bounds.


def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt,
        EXAMPLE_ITERATIONS, dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "iterations": EXAMPLE_ITERATIONS,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "hash_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_record(candidate: str, record: dict) -> bool:
    # Stored data must be validated, even when client requests
    # are not allowed to supply this metadata.
    if not isinstance(record, dict) or record.get("scheme") != SCHEME:
        return False

    iterations = record.get("iterations")
    if type(iterations) is not int:
        return False
    if not (MIN_ITERATIONS <= iterations <= MAX_ITERATIONS):
        return False

    try:
        salt_text = record["salt_b64"]
        hash_text = record["hash_b64"]
        if not isinstance(salt_text, str) or not isinstance(hash_text, str):
            return False
        if len(salt_text) > 64 or len(hash_text) > 128:
            return False  # Size cap before decoding.

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(hash_text, validate=True)
    except (KeyError, ValueError, binascii.Error):
        return False

    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8"),
        salt, iterations, dklen=DK_LEN
    )
    return hmac.compare_digest(actual, expected)


record = create_record("demo-only-not-a-real-password")
assert verify_record("demo-only-not-a-real-password", record)
assert not verify_record("wrong-password", record)
```

**Important details:**

1. A **new salt** is generated only when `create_record()` creates a new password hash. When `verify_record()` runs, the salt comes from `record`.
2. `iterations` comes from **stored metadata** and must stay within **allowed bounds** to prevent tampered data from forcing excessive computation.
3. Checking `scheme`, data types, Base64 length, and byte length are **legitimate early exits** in a protocol with a public schema.
4. Comparing **32-byte content** occurs only once data is well-formed and uses `compare_digest`, not a loop stopping at the first wrong byte.
5. Real applications also need resource error handling, password length limits, enumeration defenses, safe technical logging, versioning across multiple PRFs, and legacy record handling. Never blindly copy the example iteration cap onto existing data.
6. Do not rebuild framework hashing mechanisms if a library already provides a vetted `verify_password` format and record-upgrade capabilities.

PBKDF2 primarily increases CPU cost. **Argon2id and scrypt** add memory tuning; however, all four choices require unique salts, strong costs, and proper verification flows.

## 10. Early exit can cause bugs beyond timing

Early exit does not only relate to timing leaks: exiting early can also cause **authentication bypass** or **skipping protective checks** if checks occur in the wrong order.

### Bug 1: issuing a session immediately after password verify succeeds

```python
# WRONG PSEUDOCODE if the account requires additional authentication checks.
if password_verifier.verify(record, candidate):
    return create_full_session(user)  # Skips MFA/account status.
```

A matching hash **does not mean** the user has met every login requirement. You may still need to:

- Check for locked/suspended accounts and access permissions.
- Enforce MFA or passkey checks per policy.
- Evaluate risk signals for the session, device, and network address.
- Apply password change/reset policies, rehash, and issue sessions safely.

### Bug 2: hash parse or KDF error causing “success by default”

```python
# VERY DANGEROUS PSEUDOCODE.
try:
    valid = password_verifier.verify(record, candidate)
except Exception:
    valid = True  # NEVER DO THIS.
```

When a hash is corrupted, pepper/KMS fails, or the server is overloaded, you must **reject in a controlled way**, classify, and monitor errors; never safeguard login by treating exceptions as valid. User-facing responses should avoid exposing sensitive details, while technical logs can separate wrong passwords from infrastructure errors via **secret-free event codes**.

### Bug 3: “checking enough to fill time” triggers post-error side effects

Do not execute steps with **side effects** after detecting invalid input just to avoid a timing leak: issuing tokens, sending reset codes, modifying account info, or overwriting password records. These actions must occur only after **all required security conditions are met**. Balancing uniform responses and fail-closed behavior is part of authentication architecture.

## 11. How to measure timing without jumping to false conclusions

A single measurement rarely suffices to prove the presence or absence of a timing side channel. Evaluate **methodically in an authorized test environment**, using synthetic data and controlled load:

1. **Define the hypothesis:** are you testing first-byte leakage on a MAC, account-exists vs. non-existent differences, or malformed-parse branches? Each has a different attack model.
2. **Standardize conditions:** use the same host/infrastructure, same load, and repeat many trials; isolate application latency from network latency where possible.
3. **Measure distributions instead of one point:** gather median, p95/p99, spread, and sample size; compare input groups containing no real secrets.
4. **Control noise factors:** caches, memory buffers, database connections, JIT/runtime, CPU frequency scaling, queues, and scheduler.
5. **Prioritize code and primitive analysis:** observing “no difference” over a network does not prove an internal byte comparison is constant-time.
6. **Test concurrent resources:** dummy KDF or `sleep` may shrink one discrepancy while causing service contention; measure CPU/RAM, request rates, and errors under controlled load.

### Conceptual local measurement example

```text
Group A: two equal-length byte arrays differing at the first byte
Group B: two equal-length byte arrays differing at the last byte
Group C: two equal-length byte arrays that are equal

Run many iterations with an intentionally early-exit comparison and
a dedicated comparison function, recording timing distributions.

Goal: detect potential dependence on mismatch position,
not extrapolate from one sample to a real-world exploit claim.
```

With short inputs and modern runtimes, differences may be tiny or masked by noise. That is no reason to keep using early-exit loops for secrets: relying on a trusted safe primitive is far simpler than trying to “prove by benchmark” that custom code cannot be exploited.

## 12. Common misconceptions

**“Any early return is a timing vulnerability.”** False. Rejecting syntactically invalid input or out-of-bounds KDF parameters is a necessary safety check. Risk arises when a branch exposes **sensitive data** and an adversary can observe it.

**“No `break` in source code means constant-time.”** No. Interpreters, compilers, memory allocation, and library algorithms can alter execution paths. Use primitives verified for the platform.

**“`hmac.compare_digest()` makes the entire login request constant-time.”** False. It reduces timing leaks based on **compared content**, without controlling database lookups, KDF cost, networking, queues, or MFA.

**“With salt and Argon2id, we don't need to worry about timing.”** Principally false. Salt and KDF address **offline guessing**, not MAC/token comparisons or account existence checks. Conversely, one cannot claim per-byte recovery of a password hash is feasible simply because comparison code has an early exit.

**“Just raising KDF cost prevents account enumeration.”** Unlikely. Higher cost can actually widen the timing gap between existing and missing accounts and expose the endpoint to DoS without concurrency bounds.

**“Adding `sleep(0.2)` makes the comparison safe.”** No. Arbitrary delays are not guaranteed to mask all differences and can exhaust resources under high traffic.

**“Comparing hashes with `==` is always safe because it only checks True/False.”** Do not rely on language operators as timing-leak-resistant primitives when manually comparing auth values. For password KDFs, use library verifiers or `compare_digest` on controlled output bytes.

**“Non-existent accounts should always run a dummy hash at the most expensive configuration.”** No. A dummy hash can shrink discrepancies, yet RAM/CPU budgets, legacy costs, rate limits, and DoS still need evaluation.

**“Upgrading an old hash to Argon2id only requires hashing the stored hash string.”** False. Proper rehashing requires the **verified plaintext password** or a reset flow; changing the hash cannot erase an already-stolen legacy dump.

## 13. Practical scenario: from “wrong password error” to three timing sources

**Context:** an application has 200,000 accounts storing old bcrypt hashes and new Argon2id hashes. The engineering team discovers uneven login response times. Current code exhibits three behaviors:

1. Non-existent username: returns error immediately after lookup.
2. Existing username: runs the matching verifier, then if comparing derived keys manually, a loop does `return False` on the first differing byte.
3. After password succeeds: sometimes issues a session before checking MFA.

### Analyzing each behavior

| Behavior | Issue | Remediation direction |
| --- | --- | --- |
| Missing username returns immediately | Can expose **account enumeration** due to missing KDF cost | Generic message, rate limit, consider budgeted dummy verification and real testing |
| Byte comparison via early-exit loop | Can leak info about **compared content** if input is controllable and well-measured | Use bcrypt/Argon2id verifier or `compare_digest` when deriving manually |
| Legacy hash has lower cost than new hash | Timing differs by **hash policy/age** | Assess risk, rehash after valid verification, do not infer solely from compare |
| Issuing session before MFA | **Authentication flow bypass**, not just timing | Decouple password verify result from full session issuance |

### Improvement plan

The application should dispatch by stored algorithm, verify via the matching verifier, apply uniform error handling and traffic limits, and **only** advance to MFA/risk/session steps once the password is valid. For legacy hashes, transition to Argon2id by **rehashing the newly verified valid password with a new salt**, updating the record conditionally without overwriting concurrent password changes.

Do not just fix the byte comparison loop and declare all timing leaks solved. Evaluate **both channels**: secret content comparison and execution-path differences in the authentication system. At the same time, bound Argon2id/scrypt costs if adding dummy verification or raising work factors.

## 14. Checklist and self-check questions

### Implementation checklist

- [ ] Identified where **secret bytes or authentication values are compared**, avoiding loops that return early on the first differing byte?
- [ ] Used **dedicated verifier APIs** for Argon2id/bcrypt, or `compare_digest` properly when manually using PBKDF2/scrypt?
- [ ] Understood the scope of constant-time: **content comparison**, not strictly invariant total HTTP processing time?
- [ ] Each KDF record has a unique salt, algorithm/version/cost metadata, and is verified using the **stored salt** rather than hashing anew and comparing strings?
- [ ] Validated format, length, and `iterations/memory_cost/dkLen` bounds before running the KDF to prevent DoS?
- [ ] Assessed existing vs. non-existent account differences, error messages, and **account enumeration** risk?
- [ ] If using a dummy hash, measured CPU/RAM, concurrent verification caps, and rate-limit policies?
- [ ] No parse/KDF error path returns verification success, and no session-issuance step bypasses MFA or account status?
- [ ] Legacy KDFs/costs are verified accurately before rehashing from a valid password with a **new salt**, using safe updates?
- [ ] Passwords, MACs, tokens, or derived keys are never included in logs/traces during measurement or error handling?

### Self-check questions

1. Why can a byte-array comparison loop that does `return False` at the first differing byte create a timing side channel?
2. Why is this issue typically more direct when comparing a **client-sent MAC/token** versus a **password KDF** output?
3. Can a custom Python function XORing every byte be described as “proven constant-time”? Why or why not?
4. Which aspect does `hmac.compare_digest()` protect? What factors can still create timing differences at the HTTP level?
5. If `hash(candidate)` generates a new salt every time, why does comparing that string to `stored_hash` usually fail?
6. Is an early return on malformed input or excessive `iterations` always a vulnerability? When is it a mandatory control?
7. What information can returning a fast error on a non-existent username leak? How far does a dummy hash help, and what risks does it introduce?
8. Why cannot fixed `sleep` or raising KDF cost replace using a proper verifier?
9. After a password is correct, why must MFA, account status, session eligibility, and risk still be checked?
10. When an outdated hash is detected, what rehash workflow preserves verification capability without storing plaintext?

**Takeaway:** early exit is a normal programming technique, yet **exiting early on the first mismatch when comparing authentication values** can create a timing side channel, and **exiting early on account state** can cause account enumeration. Prefer `verify()`/`checkpw()` from password KDF libraries, use `compare_digest()` when derived bytes must be compared manually, enforce schema and resource controls before KDF, and evaluate the **entire login flow** before declaring it safe. Constant-time comparison does not replace unique salts, appropriately costed KDFs, unique passwords, MFA/passkeys, or session management.
