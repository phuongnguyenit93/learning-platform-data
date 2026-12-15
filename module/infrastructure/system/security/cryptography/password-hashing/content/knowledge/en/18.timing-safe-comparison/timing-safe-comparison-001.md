# Timing attack

## 1. What is a timing attack and why does it relate to password hashing?

A **timing attack** is a form of **side-channel attack**: instead of breaking a cryptographic algorithm mathematically, an adversary observes the **time** a system takes to process different inputs and tries to infer information that should not be disclosed. In authentication, the leaked information might be a prefix of a secret token, the existence of an account, or internal processing state.

In the **Timing and constant-time** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the overall goal is **storing and verifying passwords securely against offline guessing**, distinguishing password hashing from general-purpose encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing proper salt usage, computational cost tuning, hash upgrades, and protecting the login flow. Timing attacks remind us that **using the right KDF is necessary but not sufficient**: how results are compared, how branches are structured, and how the API responds also need to be designed securely.

Intuitive examples:

- A token comparison function stops **at the very first mismatched byte**. An input that matches more leading bytes may take longer, leaking a signal about the prefix.
- A login endpoint returns almost instantaneously if the email is not in the DB, but always runs Argon2id if the email exists and the password is wrong. An adversary can observe the time difference to **infer whether an account exists**, even though the error message is identical.
- Legacy accounts use a low cost and new accounts use a high cost. If timing is observable, the difference may reveal the **configuration cohort or migration stage** of an account.

**A timing attack does not mean you can simply use a stopwatch to recover a password.** Exploitability depends on the magnitude of the discrepancy, network/OS noise, input control, number of measurements, rate limiting, and the type of secret. We need to reduce **controllable leaks**, rather than promising that the entire system can execute in an exact absolute duration under all conditions.

### Learning objectives

After this lesson, you will be able to:

1. Explain the observation model and the conditions that turn a **timing discrepancy** into a side channel.
2. Distinguish **early-exit comparison** from **timing-safe/constant-time comparison** and understand the limits of each approach.
3. Identify leaks in token/MAC comparisons, account lookups, password checks, and hash upgrades.
4. Use dedicated APIs such as `hmac.compare_digest` and the verify functions of Argon2id/bcrypt libraries.
5. Design testing, monitoring, and login defense layers without mistaking “constant-time in one function” for “constant-time for the entire API”.

## 2. Threat model: what does the adversary actually see?

A remote attacker usually cannot read internal server variables. They only send inputs and observe the **request completion time**, status code, body content, response size, or other signals. In a threat model with code execution on the same machine/process, measurement precision and side-channel types can be completely different.

```mermaid
flowchart TD
    A["Adversary chooses input"] --> B["Sends request or calls API"]
    B --> C["System checks format / lookup / KDF / compare"]
    C --> D["Observable response and timing"]
    D --> E{"Does timing correlate with secret data?"}
    E -- "Possibly" --> F["Information leak via timing"]
    E -- "Unclear" --> G["Noise, system load, and measurement limits"]
    F --> H["Assess practical exploitability"]
```

Observed time is typically the sum of multiple components:

```text
T_observed =
    T_network
  + T_routing
  + T_database
  + T_KDF
  + T_comparison
  + T_policy_and_session
  + T_queue_and_scheduling
```

Not every component is completely under the application's control. Network, CPU, garbage collection, caches, the scheduler, and other requests can cause measurements to fluctuate. Even so, **noise is not a reliable security measure**: when many samples can be collected or measurements are taken close to the server, a systematic difference can still potentially be detected.

### 2.1. Conditions that typically increase risk

- There is **adversary-controlled input** compared against secret data or triggering different execution paths.
- Processing time depends on the **number of matching bytes**, a secret bit, account state, or attributes that should not be exposed.
- The adversary can send many probes or is positioned in a low-noise environment.
- The system lacks rate limiting, anomalous probe detection, or allows uncontrolled KDF cost selection.
- The timing difference is large relative to noise, such as a branch **skipping the KDF** versus a branch running the KDF for tens or hundreds of milliseconds.

**Distinguishing the target:** in password hashing, a slight timing difference when comparing a **derived digest** does not by itself create a path to guess a password character by character. A KDF mixes the entire password, so an attacker cannot easily control “the i-th byte of the digest matching” by tweaking one password character. More direct risks are typically prefix-based comparison of **tokens/MACs** or **distinguishing account existence** via timing. Even so, verifier comparison must still use a safe primitive to avoid introducing an unnecessary side channel.

## 3. Classic mistake: comparison that stops at the first wrong byte

Consider the pseudocode below: as soon as two differing bytes are found, the function returns immediately.

```python
def insecure_compare(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    for i in range(len(expected)):
        if expected[i] != supplied[i]:
            return False   # Early exit: the number of matched bytes can affect timing.
    return True
```

If a token is compared against a secret using this mechanism, processing time can vary when the input matches 0, 1, 2, ... leading bytes. Conceptual illustration:

| Input compared to secret `ABCD...` | Leading matching bytes | Behavior of the function above |
| --- | ---: | --- |
| `X...` | 0 | Returns after the first comparison |
| `AX...` | 1 | Returns after the second comparison |
| `ABX...` | 2 | Returns after the third comparison |
| `ABCX...` | 3 | Returns after the fourth comparison |

**The table only describes logical steps**; it does not provide nanosecond figures or guarantee that cases are always measurably distinct. Compilers, interpreters, CPUs, and network environments can make real-world measurements much more complex.

### 3.1. Do not write your own “no early return” loop and assume it is safe

Someone might try to fix it by “always iterating through all bytes”:

```python
def looks_constant_time(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0
```

This function avoids an early return inside the loop, but it is **not a verified constant-time primitive**. Language runtime, loops, object operations, optimizations, and length checks still affect behavior. For cryptographic secrets, call an API designed for timing-safe comparison rather than building your own.

**Key point:** do not rely on `==` or ordinary string comparison as a constant-time **guarantee** when verifying MACs, secret tokens, or authentication digests. Each language/library has different behaviors and guarantees.

## 4. What do timing-safe comparison and constant-time mean?

In cryptography, a routine that is **constant-time with respect to secret data** is designed to avoid control-flow branches, memory accesses, or processing durations that **depend on the secret value** within a defined scope.

That **does not mean**:

- Every request takes the exact same time down to the nanosecond.
- The function always takes the same amount of time for **all input lengths**, algorithms, or configurations.
- The entire login endpoint becomes constant-time just by using one safe comparison function.
- A library written in C/Rust automatically makes every wrapper, parser, and database lookup timing-safe.

### 4.1. The scope of the guarantee matters greatly

For example, in a function comparing two **digests of the same known length**, the goal is not to reveal the position of the first mismatched byte. Behavior with **different data types or different lengths** may be checked upfront and leak public information such as length. Therefore, for a fixed 32-byte MAC, validate the protocol format/length **first**, then compare the two 32-byte values using a timing-safe primitive.

In Python, `hmac.compare_digest(a, b)` is designed to avoid short-circuit comparison based on content. According to the Python documentation, parameters must be of compatible types; length/type mismatches can leak information about type or length, **and are not intended to leak byte values**. This explains why **byte types and fixed lengths** should be enforced by format from the start.

### 4.2. Timing and execution branches can still differ elsewhere

An API can use `compare_digest` properly and still:

1. Account not found ⇒ return an error before the KDF.
2. Account found ⇒ run Argon2id and then call `compare_digest`.

The first branch is significantly faster, allowing **account existence** to be inferred. This is an issue of **endpoint-wide control flow**, not a bug in `compare_digest`. The solution must be grounded in the authentication flow's threat model rather than merely swapping one comparison call.

## 5. Common places that create timing side-channels in a login system

| Location | Source of timing difference | Information potentially leaked | Mitigation |
| --- | --- | --- | --- |
| Token/MAC comparison | Stopping at the first wrong byte | Length of prefix matching the secret | Timing-safe primitive, fixed length, library MAC verification |
| Plaintext password comparison | Direct byte/string comparison | Signals related to secret input structure | **Never store plaintext passwords**; use a password KDF and verify API |
| Account lookup | Skipping KDF when user does not exist | Likelihood of account existence | Generic message, consider a **dummy verifier** and load limits |
| Account status check | Locked/unverified/deleted takes a different path | Account status | Design responses, check ordering, and monitoring per policy |
| Hashes with different costs | bcrypt cost 10 vs. 13, or differing Argon2id memory/time | Hash generation or account policy | Audit timing, migrate hashes, avoid exposing unnecessary metadata |
| Hash/token parser | Malformed data rejected very early | Difference between **valid/invalid format**; sometimes aids state inference | Validation, resource limits, uniform responses per goal |
| Pepper/KMS/HSM | Branches calling secret store have different latency | Key version/processing mode or system state | Fail-closed flow, timeouts/metrics, protect key boundaries |
| MFA and session issuance | Success branch performs extra work | Whether login succeeded | Do not expect to hide success; protect sessions and secrets properly |

It is not necessary to “eliminate every single difference” in the table: for instance, a successful login must handle sessions and MFA, whereas a failed login does not. The goal is to **prevent unauthorized information from leaking through branches**, especially account existence or secret values.

## 6. Python example: timing-safe MAC/digest comparison

A MAC such as HMAC-SHA-256 produces a 32-byte output. When an application needs to compare **two MAC results computed under a sound design**, use `hmac.compare_digest` instead of looping over bytes manually.

```python
import hashlib
import hmac


def calculate_mac(key: bytes, message: bytes) -> bytes:
    return hmac.new(key, message, hashlib.sha256).digest()


def verify_mac(key: bytes, message: bytes, supplied_mac: bytes) -> bool:
    # Fixed MAC length per protocol; length errors are rejected.
    if not isinstance(supplied_mac, bytes) or len(supplied_mac) != 32:
        return False
    expected_mac = calculate_mac(key, message)
    return hmac.compare_digest(expected_mac, supplied_mac)


# Use dummy key and data for illustration only.
key = b"demo-key-not-for-production"
payload = b"message"
tag = calculate_mac(key, payload)

assert verify_mac(key, payload, tag)
assert not verify_mac(key, b"other-message", tag)
```

**Security meaning:** comparing the two 32-byte MACs does not intentionally stop early when an initial byte differs. Rejecting the wrong length before comparison **can reveal the expected 32-byte length**, but here that is **public protocol information**, not a secret to be concealed.

Do not use the example above to **replace password hash verification** with direct HMAC-SHA-256 of the password. HMAC is the appropriate primitive for a MAC with a secret key; storing passwords still requires a KDF such as Argon2id, scrypt, bcrypt, or PBKDF2 under an approved policy.

### 6.1. When can things still go wrong despite using compare_digest?

- One side passes a 64-character hex string and the other passes a 32-byte digest: **mismatched types/representations**, not a comparison of two equivalent digests.
- A base64/hex parser has no size bound or accepts ambiguous input: it can cause early errors, extra load, or leak parser state.
- After comparison, the code returns vastly different responses depending on the result—whether that is appropriate depends on the protocol; never assume a timing-safe comparator hides the entire authentication decision.
- If the MAC key or pepper is compromised, timing-safe comparison **cannot fix a secret-exposure incident**.

### 6.2. Node.js example for fixed-length digests

Node.js provides `crypto.timingSafeEqual` to compare compatible Buffers or typed arrays. The API requires both inputs to have the same length and will throw an error otherwise; validate the format before calling it.

```javascript
import { timingSafeEqual } from "node:crypto";

function compareFixedSha256Digest(a, b) {
  if (!Buffer.isBuffer(a) || !Buffer.isBuffer(b)) return false;
  if (a.length !== 32 || b.length !== 32) return false;
  return timingSafeEqual(a, b);
}
```

This is still only **the comparison step**. The Node.js documentation notes that using `timingSafeEqual` does not automatically make the **surrounding code** timing-safe. You must control parsers, lookups, error paths, KDF costs, and the overall authentication workflow.

## 7. Password hashes: use the verify API instead of manual string comparison

For passwords, the proper sequence is:

```text
stored verifier (algorithm + version + cost + salt + hash)
      + candidate password
      -> password KDF verify API
      -> valid/invalid result
```

Do not do this:

```text
new_hash = password_hash(candidate, NEW_RANDOM_SALT)
return new_hash == stored_hash
```

**First reason:** a new salt makes the new hash differ from the stored one even when the password is correct. **Second reason:** arbitrary string comparison cannot replace a verify library and should not rely on `==` for a timing-safe guarantee.

### 7.1. Argon2id via `argon2-cffi`

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB; illustrative parameters.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_password_verifier(password: str) -> str:
    return hasher.hash(password)


def verify_password(stored_phc: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
```

`verify` is the API built for password hashes; it reads the salt/cost from the PHC string and verifies according to the library's implementation. **There is no need—and you should not—split out the two digest fields manually and use another comparison string to decide the result.** If a hash is malformed or has an abnormal cost, the system needs a format/resource control layer and error-handling policy to prevent a bad record from requesting unbounded RAM allocation.

**Note:** The code snippet illustrates handling the verification result; it **does not prove that everything inside Argon2id or the entire endpoint takes fixed time**. Side-channel protection must rely on an evaluated algorithm/implementation, proper configuration, and a realistic threat model.

### 7.2. bcrypt via library

```python
import bcrypt


def verify_bcrypt(stored_bcrypt_ascii: str, candidate: str) -> bool:
    try:
        password_bytes = candidate.encode("utf-8")
        encoded_hash = stored_bcrypt_ascii.encode("ascii")
        return bool(bcrypt.checkpw(password_bytes, encoded_hash))
    except (TypeError, UnicodeError, ValueError):
        return False
```

Note the **72-byte input limit** in many bcrypt implementations. Some older libraries truncate beyond the limit, while newer ones may reject it. Migrating legacy bcrypt verifiers requires testing the exact encoding/length rules previously used; do not arbitrarily “normalize” input passwords or silently truncate bytes while claiming compatibility.

### 7.3. PBKDF2-HMAC: derive digest then compare fixed bytes

For PBKDF2, if the format lacks a high-level verify API, you can use a standard derivation library and `hmac.compare_digest` to compare bytes:

```python
import hashlib
import hmac


def verify_pbkdf2_sha256(
    candidate: str,
    salt: bytes,
    iterations: int,
    expected_derived_key: bytes,
) -> bool:
    # Parameters come from a server-managed record and must be validated
    # by a parser/policy layer before calling this function.
    if not (isinstance(salt, bytes) and len(salt) == 16):
        return False
    if not (isinstance(expected_derived_key, bytes) and
            len(expected_derived_key) == 32):
        return False
    if not (isinstance(iterations, int) and
            100_000 <= iterations <= 2_000_000):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected_derived_key)
```

Here, the `iterations` bounds and salt/derived-key lengths are **policy examples**, not thresholds suitable for every system. If a DB has legacy records below the illustrative threshold, a support/migration plan is needed rather than abruptly locking out users. Stored cost must be **bounded** because corrupted or tampered metadata can cause a DoS.

Comparing digests with `compare_digest` protects against leaks at the **comparison step**. It cannot hide the difference between a 100,000-iteration PBKDF2 run and a 1,000,000-iteration run.

## 8. Non-existent accounts: why a “generic error” is not enough

Consider a system that behaves as follows:

```text
login = query_user(email)
if login is None:
    return "Invalid login credentials"

if not verify_password(login.hash, candidate):
    return "Invalid login credentials"
```

Both branches return the **same message**, yet the “account exists” branch typically runs an expensive KDF while the “does not exist” branch skips it. Response timing can provide a **user enumeration** signal.

### 8.1. Dummy verifier: one option to reduce the discrepancy

A commonly considered measure is keeping a **pre-generated valid dummy password hash** with an algorithm/cost matching the prevailing policy. When an account is not found, the system still invokes the verifier on the dummy hash before returning the error.

```python
# Architectural pseudocode: DUMMY_PHC is pre-generated using the same
# approved algorithm/cost. Do not generate a new one on every request.
def check_login(user_record, candidate_password):
    phc_to_verify = (
        user_record.password_hash
        if user_record is not None
        else DUMMY_PHC
    )
    matches = verify_password(phc_to_verify, candidate_password)
    return user_record is not None and matches
```

**What this solution achieves:** both the “not found” and “found” paths conceptually execute a password KDF operation. It can **reduce** the large gap caused by omitting the KDF.

**What it does not guarantee:**

- DB lookups and caches can still differ in timing.
- Legacy accounts may use bcrypt, PBKDF2, or Argon2id with a different cost than the dummy hash; timing can still differ.
- Branches checking account lock, MFA, pepper/KMS, rehash, or format errors have their own timings.
- Under very high load, running a KDF for every non-existent username can spike CPU/RAM and create a DoS vector.

Therefore, a dummy verifier is **a design choice with trade-offs**, not a trick that makes an API perfectly constant-time. Enumeration resistance must combine generic messages, attempt rate limiting, concurrency control, and anomalous access alerts.

### 8.2. Do not use arbitrary sleep to “perfectly balance” timing

```text
DO NOT treat this as a sufficient measure:
  if not user_exists:
      sleep(100 milliseconds)
```

A fixed sleep does not replicate the CPU/RAM work of a KDF, cannot compensate for load/queue/DB variance, and can itself cause resource exhaustion. Adding random jitter also does not protect against aggregating many measurement samples. If timing regulation is used at the response layer, it is only a **secondary layer** behind sound auth-flow design and load control, and requires real testing.

### 8.3. Login outcomes do not necessarily need the same duration

A successful login needs to create a session, write an audit log, and possibly transition to MFA; a failed login does not. Timing differences between **success and failure** are not automatically a vulnerability, because the client usually learns the outcome anyway. The goal is not to reveal **states that should not be observable**, such as account existence, MAC prefixes, or secret configurations.

## 9. Impact of salt, cost, pepper, and algorithm migration

### 9.1. Salt does not cause timing bugs if handled properly

A salt is a unique random value per hash and can be public. The verifier must reuse the **exact stored salt**. Salt is not meant to hide processing time; a KDF algorithm may perform data-dependent internal operations by specification, so side-channel evaluation must be based on the **algorithm and library**, not merely the “presence of salt”.

### 9.2. Different costs create a much larger difference than comparing a few bytes

For example, an old account uses bcrypt cost 10 while a new account uses bcrypt cost 13. bcrypt's key-expansion cost grows exponentially as `2^cost`, so the dominant work of cost 13 is roughly **8 times** that of cost 10, even though real-world wall time may not follow that exact factor. Similarly, Argon2id `m/t/p` and PBKDF2 iteration counts alter latency.

Maintaining multiple costs is **necessary for backward-compatible migration**. You cannot force the verifier to run the new cost to check an old hash without changing the computed output. Therefore:

1. Accept that some differences based on **historical metadata** may exist.
2. Do not expose an account's cost arbitrarily via the API.
3. Upgrade the hash **after the user proves knowledge of the correct password**.
4. Assess enumeration risk across account cohorts, and design rate limiting and monitoring accordingly.
5. Update the DB conditionally when rehashing to avoid overwriting concurrent password changes.

### 9.3. Pepper and KMS/HSM

A pepper is an additional secret stored outside the DB; if used, it must have key management and versioning. A remote KMS/HSM call can increase verification latency or make it vary on key errors/revocation. **Do not** omit the pepper to make a login branch faster when the secret store fails. The right design is **fail closed**, with proper timeouts, monitoring, and dependency error handling; avoid logging passwords or peppers.

## 10. Evaluating timing attacks in a testing environment

**You cannot prove a function is constant-time just by running it a few times and seeing nearly equal durations.** Conversely, observing a small difference on an endpoint in one sample does not prove successful exploitability. Separate **design review**, **functional testing**, and **statistical/side-channel evaluation**.

### 10.1. Design review first

- Does any code compare secret MACs/tokens with an early-exit loop or rely on `==` as a timing-safe guarantee?
- Does an **account-does-not-exist** branch skip the KDF completely while a wrong-password branch runs the KDF?
- Are disabled/reset/unknown account statuses returned differently in ways policy forbids exposing?
- Can the client choose the cost, algorithm, `m/t/p`, or iteration count to trigger a DoS?
- Is there broken hashing code that “generates a new salt and compares two hash strings”?
- Are the Argon2id/bcrypt library's verify APIs and `compare_digest` for fixed derived keys used properly?
- Do legacy cases, pepper/KMS, or rehash logic create significantly divergent execution branches?

### 10.2. Functional and error testing

| Case | Expected outcome |
| --- | --- |
| Valid MAC, valid length | Accepted if other conditions pass |
| Invalid MAC at first or last byte | Both rejected without relying on a hand-rolled early-exit check |
| Invalid MAC length/type | Rejected per protocol without crashing or leaking stack traces |
| Correct password against valid hash | Verification succeeds; proceed with MFA/session policy |
| Wrong password against valid hash | Verification fails; apply attempt limits |
| Non-existent account | Message does not reveal existence; dummy/KDF path per design |
| Corrupted hash or cost over threshold | Fail closed, bound CPU/RAM, record metrics without secrets |
| Legacy-cost Argon2id/bcrypt/PBKDF2 | Verify with stored parameters; rehash only upon successful verification |
| Pepper/KMS failure | Do not downgrade to pepperless verification; respond safely |
| High login load or anomalous requests | No RAM/CPU exhaustion from unbounded concurrency |

### 10.3. Measuring timing responsibly

In an **authorized testing environment**, you can compare the **latency distributions** of synthetic input groups under identical load conditions, inspecting p50, p95, p99, and variance. Many samples are needed, along with noise control, breakdown by backend node/cost, and consideration of non-cryptographic factors like cache/DB. Never use real passwords or real tokens in experiments, and never send disruptive request volumes to production.

Primitive-level constant-time evaluation tools can assist source/library audits, but they require expertise and **do not replace threat modeling**. Statistically detected differences must be traced to their root cause; **failing to detect** a difference in measurements is not proof that no side channel exists.

## 11. Defense in depth

A solid design combines:

| Layer | Action required | Goal |
| --- | --- | --- |
| **Primitive** | Use `compare_digest`, `timingSafeEqual`, KDF library verify APIs | Avoid early-exit secret comparisons |
| **Data** | Use stored salt/cost properly, versioned format, algorithm allowlist | Prevent uncontrolled error paths/downgrades |
| **Auth flow** | Reduce user-exists/user-not-found gap; use dummy verifier where appropriate | Limit account enumeration |
| **Resource management** | Bound request size, cost, and concurrent KDF tasks | Prevent DoS and limit measurement probes |
| **Account protection** | Rate limiting, credential stuffing detection, risk-based MFA/passkeys | Block online guessing and reused passwords |
| **Operations** | Latency/error monitoring, regression tests, safe hash upgrades | Reduce leaks across new releases |
| **Secrets** | Protect DB/backups, pepper (if used), tokens, and logs | Limit impact if one component is compromised |

Crucial point: **timing-safe comparison is one layer**, not the entire password protection strategy. When a DB is stolen, an attacker can test passwords **offline** with the stored salt/cost, so choosing Argon2id or a suitable KDF and strong, unguessable passwords remains essential.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Using `==` is always constant-time.” | There is no general guarantee; use dedicated primitives for secret MACs/digests. |
| “Scanning all bytes with a hand-written `for` loop is guaranteed constant-time.” | Runtime, compiler, memory access, and length still matter; use designed and audited libraries. |
| “`compare_digest` makes the entire login endpoint constant-time.” | It only addresses one step; lookups, KDF, DB, KMS, and control flow still differ. |
| “Any timing difference is enough to recover the password.” | You must consider controllable data, sample count, noise, and exploitability; do not extrapolate from a single measurement. |
| “Noisy networks make timing attacks impossible.” | Noise is not a security control; systematic differences can emerge across many samples. |
| “If an account does not exist, returning a generic error is enough.” | If the KDF is skipped, timing can still reveal account existence. |
| “Adding a 100 ms `sleep` solves it completely.” | A fixed wait does not offset KDF/DB variance and can cause DoS. |
| “Running KDF on every request eliminates the need for rate limiting.” | KDFs are expensive; attempt limits and concurrency bounds are still required. |
| “A token's length is secret so `compare_digest` must hide it.” | Many protocols publish token/MAC lengths; what must be hidden is the **value**, given a validated format. |
| “Hashing with the right salt and comparing strings with `==` is standard verify.” | Prefer the library's verify API; if deriving PBKDF2 manually, compare bytes with a safe primitive. |
| “If pepper/KMS fails, verify without pepper to stay fast.” | Dangerous downgrade; must fail closed. |
| “Measuring a few equal requests proves constant-time.” | Measurements alone cannot prove it; combine design review and methodical testing. |

## 13. Case exercises and solution outlines

### Exercise 1 — Early-exit comparison

**Prompt:** An API verifies a 32-byte HMAC using a `for` loop that returns `False` on the first differing byte. What is the problem, and what should replace it?

**Solution outline:** Timing can depend on how many leading bytes match, leaking information about the MAC. Use `hmac.compare_digest` on two byte results of the same protocol-defined length, or use the library's MAC verification API. Validate format/length separately and do not write a custom comparator.

### Exercise 2 — Skipping KDF when account is missing

**Prompt:** An endpoint returns the same message “Invalid login credentials” in both cases, but returns immediately when the account does not exist and runs 100 ms of Argon2id when it does. What risk remains?

**Solution outline:** Timing can leak **account existence**. Consider a pre-generated dummy verifier on the unknown-user branch to reduce the KDF gap, combined with generic responses, rate limiting, concurrency limits, and real measurements. Do not promise that a dummy hash makes timing strictly equal.

### Exercise 3 — Is compare_digest enough?

**Prompt:** An application uses `hmac.compare_digest` to compare two PBKDF2 derived keys, but some accounts use 100,000 iterations and others use 900,000 iterations. Can two wrong-password requests still differ in timing?

**Solution outline:** **Yes.** Byte comparison is safer at the comparator step, but the preceding PBKDF2 computation does different amounts of work. Maintain legacy verification capability, upgrade cost after successful verification, mitigate enumeration, and monitor timing risk across cohorts.

### Exercise 4 — Byte digest and hex string

**Prompt:** HMAC-SHA-256 outputs a 32-byte digest, while the token is received as a 64-character hex string. A developer passes bytes on one side and a hex string on the other into `compare_digest`. Is this right?

**Solution outline:** No. Validate the hex string format, decode it into **32 raw bytes**, and then compare it with the 32-byte digest. Type/length mismatches must be handled explicitly; do not expect the comparator to reconcile different representations.

### Exercise 5 — Inserting a fixed delay

**Prompt:** A team wants to add `sleep(0.1)` when a user does not exist and conclude the API is constant-time. Evaluate this.

**Solution outline:** Insufficient. Argon2id latency varies with cost/load and DB, queues, and KMS are also involved; a fixed sleep does not match KDF work. Analyze each branch, consider a dummy verifier, enforce attempt limits, and test timing distributions. Arbitrary waiting can also degrade service capacity.

### Exercise 6 — Should you compare Argon2id hashes manually?

**Prompt:** An application retrieves a stored Argon2id PHC string, calls `hasher.hash(candidate)` to produce a new string, and compares it against the old hash with `==`. Why does this usually fail even when the password is correct?

**Solution outline:** Calling `hash` generates a **new salt**, so the two strings will differ. Use `PasswordHasher.verify(stored_phc, candidate)` so the library reads the stored salt/parameters; only after successful verification should you consider rehashing with a new cost/salt.

### Exercise 7 — Detecting differences from a few samples

**Prompt:** Two request groups in a test environment show slightly different mean times, but each group only has three samples. Can we conclude there is an exploitable timing attack?

**Solution outline:** Not yet. You need a threat model, code inspection for related secrets, multi-sample measurements under controlled conditions, p50/p95/p99 analysis, and noise assessment. Differences can come from DB/cache/queues; conversely, seeing no difference in three samples does not prove safety.

### Exercise 8 — Changing cost across multiple nodes

**Prompt:** Nodes A and B both serve logins. A still uses legacy low-cost hashes while B begins writing new high-cost hashes. What conditions prevent locking out users and limit unnecessary leaks?

**Solution outline:** Deploy **readers compatible with the new algorithm/format across all nodes** before switching writers. Verify using the old hash's cost/salt, rehash after a valid password, and update conditionally. Protect the API from enumeration, control KDF concurrency, monitor timing discrepancies, and define a compatible rollback policy.

## 14. Implementation checklist and completion criteria

- [ ] Identified which secrets can be inferred from timing and what an adversary can observe.
- [ ] Avoided comparing MACs/tokens/digests with hand-rolled early-exit loops; used appropriate timing-safe primitives.
- [ ] Comparison inputs have protocol-defined types, encodings, and lengths.
- [ ] Used library verify APIs for Argon2id/bcrypt/scrypt; derived PBKDF2 via library and compared bytes with an appropriate primitive.
- [ ] Unique random salt per hash; verified using stored salt/parameters without generating a new salt during verify.
- [ ] Plaintext passwords are never stored; passwords, peppers, tokens, and full password hashes are never logged.
- [ ] Analyzed **user-not-found** and **wrong-password** flows to reduce account enumeration risk.
- [ ] If using a dummy verifier, benchmarked and bounded KDF load; did not claim the entire endpoint is constant-time.
- [ ] Did not bypass cost/pepper on infrastructure errors; enforced resource bounds and a fail-closed policy.
- [ ] Established a workflow to upgrade legacy hashes after successful verification with conditional DB updates.
- [ ] Deployed rate limiting, credential stuffing defenses, appropriate MFA/passkeys, and session protection.
- [ ] Added regression tests for branches, safe logging, and methodical timing measurements on synthetic data.
- [ ] Audited parsers/DB/KMS/queues rather than checking only a single `compare_digest` call.

**Completion criteria:** You can explain that a **timing attack is a time-observing side channel**, why early-exit comparisons can leak secret prefixes, when to use `hmac.compare_digest`/`timingSafeEqual` versus KDF verify APIs, and how to evaluate **account enumeration, differing costs, DoS, and the limits of constant-time** in a real-world login system.

### References

- [CWE-208 — Observable Timing Discrepancy](https://cwe.mitre.org/data/definitions/208.html): concept and timing-leak risks.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication error responses, user enumeration mitigation, and login flow protection.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDF selection, salt, cost, pepper, and migration.
- [Python hmac — compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): scope and limits of comparisons that reduce timing-attack risk.
- [Node.js crypto — timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b): length requirements and warnings about surrounding code.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): `PasswordHasher.verify` API, configuration, and hash upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 model, variants, and parameters.
