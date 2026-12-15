# Insecure string comparison: timing leaks and how to prevent them

> **Chapter:** Timing and constant-time
>
> **Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salt usage, tuning computational cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Identify secret string comparisons whose timing is data-dependent, understand the mechanics of timing-based information leakage, know how to use safe comparison APIs for MACs/tokens, and **avoid confusing** constant-time comparison with a complete password hash verification workflow.

## 1. Why does string comparison relate to security?

Authentication applications routinely check a client-supplied value against a stored or freshly computed value: passwords, message authentication codes (**MAC**), HMAC signatures, API tokens, password reset tokens, nonces, or one-time codes.

An ordinary comparison can **return immediately upon finding the first differing character**. If an attacker is allowed to submit many trial values and observe processing time, they can indirectly infer **how many leading bytes matched**. This is a form of *timing side channel* — an information leak through time.

As a conceptual example, suppose the server holds a secret string and the check runs left to right:

~~~text
Correct secret:  7FQ8M2...
Trial value A:   XXXXXX...     -> wrong on first character
Trial value B:   7XXXXX...     -> must check one more character
Trial value C:   7FXXXX...     -> must check two more characters
Trial value D:   7FQXXX...     -> must check three more characters
~~~

This is an **illustrative risk example**, not a claim that every comparison in every language executes character-by-character like this. Compilers, runtimes, CPUs, and comparison function implementations determine exact timing details. However, when security depends on not leaking bytes of a secret, **ordinary string comparison operators must never be assumed constant-time**.

### Attack model

A scenario poses risk when these factors align:

1. The server holds a secret value, such as a MAC or token.
2. An adversary can submit many candidates and receive responses.
3. The verification path has timing that depends on the data being compared.
4. The adversary can collect and analyze enough samples to filter out network or server load noise.

Remote timing measurements are usually harder than in-process measurements due to network latency, queues, and system noise; **hard does not mean impossible**. Network noise should not be treated as a cryptographic defense.

## 2. How does insecure comparison work?

### 2.1. Early-exit loop

An **intentionally readable but insecure** implementation:

~~~python
def insecure_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    for i in range(len(a)):
        if a[i] != b[i]:
            return False  # Early exit at the first mismatched byte.

    return True
~~~

For equal-length strings, the loop iteration count in this code depends on the index of the first differing byte. This is an obvious flaw if **a** or **b** contains a sensitive value that must be checked without leaking its prefix.

In this very simplified form, execution time can be approximated qualitatively as:

\[
T \approx T_0 + k \cdot T_{\mathrm{step}},
\]

where **k** is the number of leading bytes checked before a mismatch is found. This is a qualitative model, not an exact timing formula across all CPUs or languages.

### 2.2. Ordinary comparison operators

The following expressions **should not be assumed to provide a constant-time guarantee**:

~~~python
# Do not use == if security requires timing-safe comparison.
if provided_tag == expected_tag:
    accept_request()
~~~

~~~javascript
// Likewise has no constant-time guarantee for secret comparison.
if (providedToken === storedToken) {
  allowAccess();
}
~~~

This **does not mean every == or === always leaks prefixes by the same rule**. The issue is that those operators carry no cryptographic contract ensuring timing is independent of secret content. Runtime optimizations, lengths, and string representations can also introduce other forms of variation.

### 2.3. Length comparison can also leak information

Functions often check length before comparing byte by byte. If the **length of a secret is information that must be hidden**, an early-exit branch on length mismatch can also become a side channel.

In many MAC protocols, the tag length is **fixed and public** (for instance, HMAC-SHA256 outputs 32 bytes), so rejecting wrong-length inputs leaks no new secret. However, when checking a secret string whose length is not public, the **entire protocol** must be designed so it does not inadvertently leak the length.

## 3. What do timing-safe and constant-time mean?

A **timing-safe** comparison is designed so that processing time **does not depend on the position of differing bytes** for inputs within its supported domain, typically **two equal-length buffers**. It does not attempt to hide buffer lengths if the public API requires them to be the same size.

An illustrative design that inspects every byte:

~~~text
Only when input lengths are already equal:
    diff = 0
    for each position i:
        diff = diff OR (a[i] XOR b[i])
    matches when diff == 0
~~~

The loop above demonstrates the concept: do not return as soon as one mismatched byte is seen; iterate over every position. **Do not implement this example yourself in production**: compilers can optimize it away, runtimes can introduce data-dependent branches or lookups, and proving constant-time at the machine level is non-trivial. Use an API built, tested, and maintained for cryptographic purposes.

**Two important limits:**

- “Constant-time” usually means **independent of secret content within a specific operation**, not that every request takes the exact same wall-clock time down to the nanosecond. Scheduling, caches, CPU, and networking still cause variation.
- A timing-safe API only protects the **comparison step**. If code before or after that step branches on a secret, returns different errors, or takes different amounts of time, the overall flow can still leak.

## 4. Python: using hmac.compare_digest for MACs or tokens

In Python, **hmac.compare_digest()** is designed to compare more safely against prefix leaks via timing. Whenever possible, operate on **bytes**, rather than comparing Unicode strings or writing character-by-character comparison loops.

Example verifying an HMAC-SHA256 tag for a message (assuming the secret key is provided by the application's secret manager):

~~~python
import hmac


def verify_hmac_sha256(
    message: bytes,
    received_tag_hex: str,
    secret_key: bytes,
) -> bool:
    # Full HMAC-SHA256 is 32 bytes = 64 hex characters.
    # Tag length is a public parameter of this protocol.
    if not isinstance(received_tag_hex, str) or len(received_tag_hex) != 64:
        return False

    try:
        received_tag = bytes.fromhex(received_tag_hex)
    except ValueError:
        return False

    expected_tag = hmac.digest(secret_key, message, "sha256")
    return hmac.compare_digest(expected_tag, received_tag)
~~~

In this code:

1. **HMAC** uses a secret key to authenticate the integrity/origin of a message. The key must come from a secret management system, not be hard-coded or logged.
2. Tag length is **part of the protocol**, not something to be inferred from secret data.
3. After parsing, both inputs to compare_digest are **bytes** of the same expected length.
4. Do not use == to compare tags and never print tag contents or keys to logs.

**Note:** compare_digest() can leak information about **type or length** when they do not match; its guarantee does not cover hiding input length. Rejecting tags with the wrong type/length is reasonable in an HMAC-SHA256 protocol with a public tag length.

### High-entropy tokens differ from human passwords

A randomly generated high-entropy reset token has a different threat model from a user-chosen password. When storing a token solely for verification, a system can store a **digest of a sufficiently strong random token** and use compare_digest at the byte-matching step, alongside enforcing expiration, single-use, and access controls:

~~~python
import hashlib
import hmac
import secrets


def issue_reset_token() -> tuple[str, bytes]:
    raw_token = secrets.token_urlsafe(32)  # Random token, high entropy.
    stored_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    return raw_token, stored_digest


def token_matches(presented_token: str, stored_digest: bytes) -> bool:
    if not isinstance(presented_token, str):
        return False
    candidate_digest = hashlib.sha256(
        presented_token.encode("utf-8")
    ).digest()
    return hmac.compare_digest(candidate_digest, stored_digest)
~~~

This is strictly a **token storage and matching example**; it omits binding the token to an account, database storage, expiration, revocation/single-use, and rate limiting. All of those are mandatory in a real system. SHA-256 is appropriate for **strong random high-entropy tokens** in a sound design; **it must never be applied to user-chosen passwords**, because SHA-256 is far too fast against offline guessing.

## 5. Node.js: using crypto.timingSafeEqual under the right conditions

In Node.js, the standard **node:crypto** library provides **timingSafeEqual()** to compare byte buffers of equal length.

~~~javascript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhookHmac(messageBuffer, providedHex, secretKey) {
  // HMAC-SHA256: 32 bytes corresponding to 64 public hex characters.
  if (
    typeof providedHex !== "string" ||
    !/^[0-9a-fA-F]{64}$/.test(providedHex)
  ) {
    return false;
  }

  const received = Buffer.from(providedHex, "hex");
  const expected = createHmac("sha256", secretKey)
    .update(messageBuffer)
    .digest();

  // timingSafeEqual requires two buffers of equal length.
  return timingSafeEqual(expected, received);
}
~~~

**Key points to remember with timingSafeEqual:**

- This is a buffer/byte comparison API; **do not use === to compare HMAC signatures**.
- Both inputs must be **equal in length**; otherwise, the API throws an error. The example validates the tag format first, since the HMAC-SHA256 length is publicly specified.
- Use the **exact signed message bytes**; do not arbitrarily parse JSON and re-serialize it in a new order, because changing the bytes changes the HMAC and breaks verification.
- The function name does not guarantee that **surrounding code** is constant-time. User lookups, authorization checks, error responses, and other branches must still be evaluated separately.
- Do not try to “fix” a wrong-length tag by truncating or zero-padding it and treating it as valid. The protocol should define an explicit length and reject malformed input.

## 6. For password hashing, do not compare hash strings manually

This is an especially important point in the password hashing module.

### Wrong: hash the candidate password and compare two strings

~~~python
# WRONG: PasswordHasher generates a random salt on every hash call,
# so hashing the same password twice usually produces different encoded hashes.
candidate_hash = hasher.hash(candidate_password)

if candidate_hash == stored_password_hash:
    allow_login()
~~~

The code above is wrong **even before considering timing leaks**: because the new salt differs from the salt stored in the old hash, two Argon2id strings cannot be compared directly like that.

### Right: call the password hashing library's verify API

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, illustrative parameters.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def password_matches(candidate_password: str, stored_hash: str) -> bool:
    try:
        # The library reads salt and m/t/p from stored_hash, then verifies.
        return hasher.verify(stored_hash, candidate_password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Record/config errors should trigger internal alerts without logging secrets.
        raise RuntimeError("Stored password hash cannot be verified") from exc
~~~

**Why is the verify API better?**

1. It uses the **stored salt**, rather than generating a new salt to compare two encoded strings.
2. It reads the **algorithm and work factor** from the hash data, verifying legacy records with the exact parameters that created them.
3. Cryptographic libraries are designed to check digests via an appropriate mechanism instead of having the application manually compare encoded strings.
4. It enables checking whether a rehash is needed after the password succeeds, upgrading hashes from older algorithms/costs to current configurations.

The same **principles** apply to bcrypt, scrypt, and PBKDF2:

| Algorithm | Right approach | What not to do |
| --- | --- | --- |
| **Argon2id** | Use the verify API against the encoded hash containing salt/m/t/p. | Call hash(password) with a new salt and use == to compare PHC strings. |
| **bcrypt** | Use the library's checkpw/verify API against the stored hash. | Truncate passwords manually or compare encoded strings; many bcrypt implementations have a 72-byte limit. |
| **scrypt** | Verify with stored N/r/p and salt, comparing **digest bytes** with a timing-safe or high-level library API. | Compare digests with an early-exit loop or ignore metadata. |
| **PBKDF2-HMAC** | Use the exact stored PRF, iterations, salt, and output length, and compare digests with a safe API. | Compute PBKDF2 with new iterations to verify an old record and compare text strings. |

**Constant-time comparison does not replace a KDF.** Merely replacing == with hmac.compare_digest() over **SHA256(password)** still does not make password storage secure: an attacker with a DB dump can try SHA-256 very rapidly offline. You need a **unique salt + a dedicated password-hashing algorithm + an appropriate cost**, while also protecting the login flow.

## 7. Where else do timing leaks appear in an authentication flow?

Even when MACs are compared with a timing-safe API, other steps can still leak information.

| Location | Symptom | Defense direction |
| --- | --- | --- |
| **Account exists / does not exist** | Existing accounts run Argon2id, whereas non-existent accounts are rejected immediately. | Reduce processing gap, consider an appropriate dummy password hash, and test end-to-end latency. |
| **Wrong password / locked account** | Very different messages, HTTP codes, or processing times. | Return a generic auth error; manage lockout/rate-limit policies without exposing sensitive info. |
| **Token checks** | Comparing tokens with == or early-exit loops. | Use timing-safe comparison after parsing into proper byte format. |
| **Missing pepper or key version** | Error path skips password hashing and returns immediately. | Fail closed, monitor operations, design responses not to leak account metadata. |
| **Old hash / new hash** | Argon2id, bcrypt, or PBKDF2 take different amounts of time. | Maintain a migration plan, monitor timing observation risks, and upgrade hashes in a controlled manner. |
| **MFA, password reset, session creation** | Some branches return results or hit the database differently. | Analyze timing and response content **across the entire protocol**, not just the final comparison. |
| **Authorization checks** | Early decision branches based on information that should not be exposed. | Review error and timing consistency in sensitive APIs. |

### Account enumeration via timing example

An application has this logic:

~~~text
If account not found:
    return "Invalid credentials" immediately
If account found:
    run Argon2id verify then return "Invalid credentials"
~~~

Even though **the two text responses are identical**, the cost difference of running Argon2id can let an adversary guess whether an account exists. One way to reduce the leak is to prepare **a valid dummy hash** with a cost matching the current policy and perform a dummy verify when an account is not found.

~~~text
user = find_user(identifier)
hash_to_verify = user.password_hash if user exists,
                 otherwise use pre-generated dummy_hash per policy
ok = password_hasher.verify(hash_to_verify, password_input)

succeed only if user exists, ok == true
and MFA/account policies are satisfied
~~~

The dummy hash must be generated **in advance**, not newly hashed on every request; all paths must respect resource bounds. This is only a **discrepancy-reduction measure**, not proof that the entire processing path is constant-time: DB queries, legacy hash parameters, caching, rate limiting, and account status can still create differences.

### Do not “patch” timing with random sleeps

Adding a random sleep to every response can make measurement harder, but it does not fix the root cause: with enough samples, the mean difference can still emerge. What matters is **eliminating secret-dependent branches at the check point**, reducing protocol discrepancies, and using rate limiting to cap the number of measurements an adversary can take.

## 8. Distinguishing online timing leaks from offline password guessing

These two attack types both involve authentication but have different targets and defenses:

| Criterion | Timing attack via API | Offline password guessing |
| --- | --- | --- |
| **What does the adversary need?** | Send many requests, observe timing/outputs. | Have a copy of the password hash and salt (often from a DB breach). |
| **Exploited information** | Data-dependent timing in a comparison or execution path. | Guessable passwords and too-low cost per hash. |
| **Primary defenses** | Timing-safe comparison, reduce error/timing discrepancies, limit request volume. | Argon2id/scrypt or dedicated algorithm, unique salt, strong work factor, hard-to-guess passwords. |
| **Server-side rate limiting?** | Helps reduce measurement count and online guessing speed. | **Does not** stop guessing on hardware outside the server. |
| **Is one step enough?** | No; a timing-safe API does not make the whole request safe. | No; salt and KDF still require strong passwords, DB protection, and incident response. |

In other words, **hmac.compare_digest() does not turn SHA-1(password) into a good password hash**, and **strong Argon2id does not automatically make token comparison with == timing-safe**. Each mechanism solves a different problem.

## 9. Security testing and effectiveness evaluation

### Functional testing first

Do not use a few timing runs as the sole criterion. First verify correctness of **verification semantics**:

~~~python
import hmac


def tags_match(tag_a: bytes, tag_b: bytes) -> bool:
    if len(tag_a) != 32 or len(tag_b) != 32:
        return False  # 32 bytes is the public length of HMAC-SHA256.
    return hmac.compare_digest(tag_a, tag_b)


reference = bytes.fromhex("ab" * 32)
assert tags_match(reference, reference)
assert not tags_match(bytes.fromhex("00" + "ab" * 31), reference)
assert not tags_match(bytes.fromhex("ab" * 31 + "00"), reference)
assert not tags_match(reference[:-1], reference)
~~~

The test suite above checks that **the function returns the right result** for matching tags, first-byte mismatch, last-byte mismatch, and wrong length. **It does not prove constant-time execution.** Timing assurances must rely on documented APIs, library audits, and specialized multi-sample testing if the system has strict side-channel requirements.

### Code review practices

When auditing an authentication system, ask:

1. Are tokens/MACs/signatures compared anywhere using ==, ===, equals(), or hand-written loops?
2. Does any code check the first matching byte and exit early, or report the differing position?
3. Is the timing-safe API called with the **correct byte type and protocol-defined length**?
4. Do parse/error outcomes before the comparison leak **secrets**, or only public formatting?
5. Does password hashing use **Argon2id/bcrypt/scrypt/PBKDF2** verify rather than manually comparing PHC strings or SHA-256(password)?
6. Do account lookup, missing-user handling, locked accounts, MFA, and error responses have easily exploitable discrepancies?
7. Are rate limiting, hash concurrency caps, TLS, and monitoring of failed authentications in place?

### Why measuring timing is harder than reading code

API latency includes network time, database queries, queues, CPU scheduling, garbage collection, and caching. Side-channel attacks can rely on **statistics across many samples**, not just a single request. Performance testing on a developer laptop or a single p50 measurement is not enough to conclude no leak is possible.

Conversely, merely spotting a branch in code does not confirm it is remotely exploitable under real conditions. Good assessment **states the threat model explicitly**, removes secret comparisons lacking timing-safe guarantees, and tests the entire protocol on representative infrastructure.

## 10. Common mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| Comparing tokens/MACs with == or === because “the string is short”. | No guarantee that timing is independent of secret bytes. | Use compare_digest()/timingSafeEqual() with byte formatting. |
| Writing a for loop and returning false on the first differing byte. | Timing can depend on the position of the first mismatch. | Use a maintained cryptographic comparison API. |
| Writing a custom XOR loop and claiming it is “constant-time”. | Compiler/runtime optimizations can introduce variance; hard to verify. | Use trusted libraries and audit the whole system. |
| Calling timingSafeEqual with two Buffers of different lengths. | Node.js throws an error; if unhandled, it can leak errors/state. | Define public tag length, validate format and buffers beforehand. |
| Assuming compare_digest() hides everything, including length. | The API does not guarantee hiding input type/length. | Design protocols with fixed lengths or clear policies. |
| Hashing Argon2id with a new salt and comparing hash strings against the old hash. | Different salts yield different strings even for the right password. | Use the library's password_hasher.verify(). |
| Storing SHA-256(password) and comparing with compare_digest. | Timing-safe comparison does not stop offline guessing with a fast hash. | Use dedicated password hashing with salt and cost. |
| Rejecting non-existent users immediately while running KDF for existing users. | Can leak account status via timing. | Consider dummy hash, generic messages, rate limiting, and full-flow evaluation. |
| Adding a random sleep and treating it as a fix. | Does not eliminate secret-dependent branch differences. | Fix the underlying comparison/logic and reduce gaps at the source. |
| Logging secrets/tokens/passwords to measure timing. | Creates a new data-exposure vulnerability. | Log only aggregated stats, error codes, and timings without secrets. |

## 11. Real-world scenario and checklist

A webhook-receiving service has HMAC-SHA256 signatures formatted as 64 hex characters, along with a login API using Argon2id. In legacy code, the webhook verifies signatures via ordinary string comparison, while the login API calls hasher.hash(password) and compares the PHC string against the stored hash.

**These two bugs must be fixed in two different ways:**

1. **Webhook:** parse the hex tag after validating length, compute HMAC over the **exact message bytes** with a server-managed secret key, then use hmac.compare_digest() or timingSafeEqual() to compare **two byte digests** of the same length. Reject invalid signatures; do not log keys/tags.
2. **Login:** stop hashing with a new salt to compare strings. Use **Argon2id verify()** against the stored hash so the library reads the stored salt and m/t/p. Upon successful verification, if the cost is outdated, rehash the submitted password with a new salt and perform a conditional update.
3. **API flow:** audit handling of non-existent accounts, error messages, MFA, rate limiting, and concurrent KDF task caps. Timing-safe comparison does not replace these layers.

### Completion checklist

- Secret MACs/tokens are compared using a **timing-safe** API on properly formatted bytes.
- Early-exit comparison loops are not used where timing results could leak secrets.
- Clearly defined whether **tag length** is public; never assume the API hides length as well.
- Password hashes are **verified by a dedicated library**, never by manually comparing encoded strings.
- Unique random salt per hash, work factor benchmarked under load, and a hash upgrade plan in place.
- Uniform messaging and reduced execution-path gaps for failed logins; do not claim the entire protocol is constant-time without verification.
- TLS, rate limiting, MFA where appropriate, session protection, and hashing task controls to prevent overload.
- Functional testing and timing risk assessment under a **realistic threat model**; never log secrets.

**Takeaway:** Insecure string comparison can leak information via response times when a check depends on the position of the first mismatch. Use timing-safe APIs for MACs/tokens instead of ordinary comparisons. Specifically for passwords, use **Argon2id/bcrypt/scrypt/PBKDF2 with salt, appropriate cost, and a verify API**; timing-safe comparison is only one component of a secure authentication system.

**References:** [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest), [Node.js crypto.timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). When implementing, consult the documentation for your exact library version and real-world security requirements.
