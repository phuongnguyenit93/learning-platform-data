# Branch-dependent timing discrepancies in password verification

## 1. An API can return the same message and still leak information

Consider a login service with two execution paths:

```python
# COUNTEREXAMPLE: do not apply verbatim in a real system.
def login(email: str, candidate_password: str) -> bool:
    account = find_account(email)
    if account is None:
        return False                # Returns immediately.

    return verify_password(
        account.password_hash,
        candidate_password,         # May take tens or hundreds of ms.
    )
```

Suppose both cases return HTTP 401 and the message “Invalid login credentials”. If the email address **does not exist**, the application skips password hashing; if the email **exists**, the application runs Argon2id/scrypt/bcrypt/PBKDF2 with a substantial work factor. The timing difference can repeat reliably enough for an observer to **infer which accounts exist**, even though the response body is identical.

This is an example of **branch-dependent timing discrepancy**, a form of side channel. There does not need to be a flawed hash comparison loop: time can differ because **different application branches perform different amounts of work**.

This lesson belongs to the **Timing and constant-time** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. Its focus is understanding timing leaks during **password verification** and protecting the login flow against data inference or guessing, while clearly distinguishing safe comparison techniques from full-flow authentication protection.

After this lesson, you should be able to answer:

1. Which branches cause observable timing discrepancies?
2. Why does `hmac.compare_digest()` not automatically fix the “account does not exist” branch?
3. When should a **dummy password hash** be used to narrow the gap, and what operational costs does it incur?
4. Why do differing algorithms, salts, and work factors on legacy hashes make equalizing timing harder?
5. How should you test and operate the system to reduce leaks without introducing denial-of-service risks?

## 2. What information can processing time reveal?

An `if` or `return` branch is an ordinary programming construct. It becomes a security issue when the branch condition depends on **information the caller is not permitted to infer**, and processing time allows distinguishing the cases.

### 2.1. Common branches in authentication

| Condition | Fast branch | Slow branch | Potentially inferred information |
| --- | --- | --- | --- |
| Account exists? | Account not found → return error | Account exists → run password KDF | List of valid emails/usernames |
| Account has password or SSO-only? | No hash → return error immediately | Has hash → verify | Login method or account state |
| Stored hash valid? | Parse error → exit | Valid hash → KDF | Account classification or internal error if outsiders control related input |
| Old or new hash? | Lightweight algorithm/cost | Heavy algorithm/cost | Signal of account age/security configuration |
| Account locked? | Exit before verify | Normal account → verify | Lock, activity, or risk state of the account |
| Pepper/KMS available? | Key error → exit | Fetch key and run verify | System dependency state; sometimes account state |
| Password matches? | Wrong → return error | Correct → rehash, query MFA/session | Latency of success branch differs from failure branch; assess per threat model |

Not every discrepancy is an exploitable vulnerability. For instance, a user who logs in successfully normally receives a completely different response than on failure; this may be **intended to be public**. The primary concern is properties **not meant to be disclosed**, such as account existence, account state, authentication method, or secret-related details.

### 2.2. Simple timing model

You can picture a request's processing time as:

```text
T_response
  = T_network + T_lookup + T_validation + T_password_verify
  + T_policy + T_MFA_or_session + T_queue + T_noise
```

If one branch skips `T_password_verify`, which consumes substantial CPU/RAM, the overall discrepancy can be clear. Network latency, caches, and queues add noise, yet **noise does not guarantee security**: a consistent difference can still be detected through repeated observations under certain conditions.

Conversely, a small sample of a few requests on a laptop is not enough to prove a system leaks remotely or is safe. Assessment must follow the threat model, observability, and empirical statistics.

## 3. Which exact problem does constant-time comparison solve?

A classic mistake is comparing two byte sequences **and stopping immediately upon encountering a differing byte**:

```python
# COUNTEREXAMPLE: academic illustration; DO NOT use to compare secrets/verifiers.
def unsafe_equal(actual: bytes, expected: bytes) -> bool:
    if len(actual) != len(expected):
        return False
    for a, b in zip(actual, expected):
        if a != b:
            return False
    return True
```

If two sequences share a longer matching prefix, the loop may traverse more bytes before returning. Timing **can** depend on mismatch position. For certain protocols, this is the exact kind of signal that exposes secrets or authentication codes.

In Python, when you genuinely need to compare **two byte verifiers** derived from a KDF such as PBKDF2, use:

```python
import hmac

matched = hmac.compare_digest(actual_verifier, stored_verifier)
```

Key points to understand:

- `compare_digest` is designed to avoid prominent timing dependence on the **content** of the two values; do not use a loop that returns immediately when the first byte differs.
- Both inputs should have the **same type and expected length**. Different types/lengths can still behave differently and cannot be assumed to leak nothing. Verifier formats should be fixed, with metadata validated before comparison.
- Never compare a **plaintext password** directly against a verifier; first compute the KDF with the proper salt and historical parameters.
- For **Argon2id/bcrypt**, prefer the dedicated library's `verify()` or `checkpw()` API instead of re-hashing and comparing manually.

**Most importantly:** a `compare_digest` call after PBKDF2 only addresses **how two byte arrays are compared at the final step**. It does not cause the **missing-account** branch to suddenly run PBKDF2, nor does it remove discrepancies from database queries, pepper lookups, account locks, or rehashing.

## 4. Differences between “account exists” and “account does not exist”

In the opening example, if an account does not exist, the application returns an error immediately. To reduce the signal from skipping the password KDF, a common technique is preparing a **valid dummy hash** and running verification against the dummy hash on the missing-account branch.

```mermaid
flowchart TD
    A["Receive identifier + candidate password"] --> B["Apply size limits and anti-abuse checks"]
    B --> C["Lookup account"]
    C --> D{"Valid verifiable hash exists?"}
    D -->|Yes| E["Use account's password hash"]
    D -->|No| F["Use valid dummy hash for current policy"]
    E --> G["Library verifies candidate password"]
    F --> G
    G --> H{"Real account and verify succeeded?"}
    H -->|No| I["Generic error response"]
    H -->|Yes| J["Proceed to account status, MFA, session"]
```

### 4.1. What is the purpose of a dummy hash?

When no real record exists, the application uses a **pre-generated password hash** with an algorithm and cost matching the common case. It still runs verification against the candidate password, yet **the result can never produce a real login** without a valid account.

A dummy hash:

- **Is not a fallback account**; it must never be tied to a session or access rights.
- **Is not a shared dummy password for logging in**; even if the caller knows the input used to generate the dummy hash, access must still be denied when no real account exists.
- Should be generated **once at startup** or managed as a valid verifier, rather than calling `hash()` to generate a new salt on every non-existent request.
- Only reduces one source of timing discrepancy; it does not guarantee every request has identical latency.

### 4.2. Discrepancies can still exist

A dummy hash does not make database queries uniform. Cache hits/misses, legacy hash settings, KDF iteration counts, account status checks, and KMS communication can still differ. Furthermore, if real users have low-cost bcrypt while others have high-cost Argon2id, a single Argon2id dummy cannot simultaneously **match the cost** of every account.

To curb enumeration, you must address HTTP body content, status codes, error workflows, and major timing gaps **together**; prioritize standardizing hash versions through safe migration. Dummy verification is a **mitigation**, not proof that an endpoint is cryptographically constant-time.

## 5. Python example: Argon2id verification with a dummy hash

This example illustrates a service **using only Argon2id for accounts with passwords**, with structure/cost controlled in the database. All database and session interactions are simplified here; real applications require rate limiting and concurrent hash limits.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: roughly 64 MiB, needs benchmarking
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Generated once at application startup, NOT per login request.
# This is not a login-capable account.
DUMMY_HASH = password_hasher.hash("dummy-only-not-an-account")
MAX_PASSWORD_BYTES = 4096


def check_password_step(
    stored_hash: str | None,
    candidate_password: str,
) -> bool:
    """Returns only the password check step result; does not issue a session."""
    # Size limit must apply equally to existing and non-existent accounts.
    # This function receives stored_hash from server data, not client requests.
    if len(candidate_password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return False

    account_has_hash = stored_hash is not None
    verifier_hash = stored_hash if account_has_hash else DUMMY_HASH

    try:
        verified = password_hasher.verify(verifier_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        verified = False

    # Real-account condition is MANDATORY: dummy hash can never log in
    # even if the caller knows the password used to create the dummy.
    return account_has_hash and verified
```

This models a single **step** in a system, not a complete `login()`. The example applies the size limit before checking account existence, so the oversized-input branch does not depend on the account. However, a real system must also handle invalid encodings, unexpected library exceptions, and malformed metadata from the database.

### 5.1. Behavior illustration

```python
real_hash = password_hasher.hash("MatKhauRieng-ChiDeMinhHoa!")

assert check_password_step(real_hash, "MatKhauRieng-ChiDeMinhHoa!")
assert not check_password_step(real_hash, "khong-phai-mat-khau")
assert not check_password_step(None, "khong-phai-mat-khau")
assert not check_password_step(None, "dummy-only-not-an-account")
```

**Conditions for using this pattern:** assumes all existing accounts store valid Argon2id hashes with costs within the deployed range. If the system has legacy bcrypt/PBKDF2/scrypt hashes, you need a verify router and compatible dummy strategy **designed and benchmarked separately**; a single dummy hash will not equalize timings across different algorithms.

When the password is correct, the application may need to check `check_needs_rehash()` and generate a new hash, though **this should only happen after successful verification**. The success branch naturally differs and may be observable via login outcome; MFA paths, session controls, and other state-leak risks still require evaluation.

### 5.2. Why not generate a dummy hash on every request?

`hash()` produces a **new hash** with a random salt and work factor; then `verify()` runs yet another hash computation. If the missing-account branch generates a dummy hash each time while the existing-account branch only verifies, the timing gap can **widen** and consume extra resources. This also creates an easy overload vector.

Therefore, create/register a valid dummy verifier ahead of time, verify exactly once per corresponding request, and bound concurrent KDF work.

## 6. Malformed hashes, locked accounts, and multiple login methods

Timing differences do not live solely in `if account is None`.

### 6.1. Invalid hashes or unsupported algorithms

For example, the database contains a corrupted string, or metadata declares an unusually large `iterations` count. The library may **fail parsing and return quickly** instead of running the KDF.

In trying to equalize timing, never:

- Accept algorithms or parameters arbitrarily specified by the client.
- Try a series of algorithms against the same password until one matches.
- Use extreme or unbounded cost values from a bad record, causing a DoS.
- Ignore hash/pepper errors and issue a session via a weaker “fallback” branch.

The solution is defining an **allowlist of valid historical formats**, bounding costs, logging operational errors internally without secrets, and providing appropriate reset/recovery flows. A deliberate dummy verify on an error path can be considered, but its cost must be measured and it must not hide prolonged data corruption incidents.

### 6.2. Locked or suspended accounts

The branch:

```text
if account.locked:
    return "Invalid login credentials"

verify_password(...)
```

can leak lock status through timing if that status is supposed to stay private. Evaluate check ordering, generic responses, authentication policy, and **whether running the KDF in the locked branch is warranted**. There is no universal answer: always running the KDF for locked accounts increases resource-attack surface. Define explicit disclosure goals and measure actual risk.

### 6.3. SSO accounts or accounts without a local password

If an SSO-only account lacks a password hash and the system returns immediately, the password login path can expose the account's **authentication method**. Depending on the risk model, you can handle missing passwords via dummy verification or separate the SSO flow into a distinct experience with an evaluated response policy. Never assign a default password or fabricate a fake account just to equalize timing.

### 6.4. Pepper and KMS/HSM

If password hashes use a pepper, the verification path may call a secret store. Differences between cache hits/misses, key versions, or KMS outages can create noticeable discrepancies. However, **never fall back to pepperless verification** when KMS fails; an incomplete verification must never be treated as valid. Separating infrastructure failures in internal monitoring from public errors must be intentional.

## 7. Multiple algorithms and work factors complicate timing further

Suppose a service has three account cohorts:

| Cohort | Hash format | Verification cost |
| --- | --- | --- |
| A | Legacy bcrypt cost | Depends on cost and bcrypt library |
| B | PBKDF2-HMAC-SHA256 with legacy iterations | Primarily CPU, depends on iteration count |
| C | Argon2id with current `m,t,p` | CPU and RAM, depends on parameters |

Processing time can differ across cohorts. An attacker does not necessarily infer passwords, but they can receive a signal about **account type or system generation**; in some architectures, that signal can aid target selection.

### Mitigation principles

1. Store the exact algorithm, version, salt, and cost in the verifier. Verify **using historical parameters** before upgrading.
2. Allow only deployed, vetted formats; set CPU/RAM and input length limits.
3. **Upgrade hashes after a valid login**: generate a new salt and hash with current settings, then update conditionally.
4. For accounts that have not logged in for a long time, consider a verified reset path if older algorithms need to be retired.
5. Measure timing distributions per cohort to understand observable differences; avoid claiming “constant-time” for the entire API while legacy hashes remain.

You cannot take an old bcrypt digest and “edit its metadata” to Argon2id. A hash is one-way: producing a valid new verifier requires the **user's freshly submitted, verified password** or a new password via a valid reset flow.

### Comparison with offline guessing defenses

| Component | What does it help with? | What can it NOT replace? |
| --- | --- | --- |
| **Independent salt** | Reduces matching hashes across accounts and precomputed table reuse | Does not make each trial slow by itself |
| **Argon2id/scrypt/bcrypt/PBKDF2 work factor** | Increases work/cost per password guess against a dump | Does not prevent API account enumeration on its own |
| **Constant-time verifier comparison** | Reduces one type of byte/prefix leak | Does not fix lookup branches that skip the KDF |
| **Reasonable dummy verify** | Shrinks large gap between existing and missing accounts | Does not ensure equal API-wide timing; consumes resources |
| **Rate limit + MFA** | Blocks online password guessing and account takeover | Does not directly slow hash cracking against a database dump |

## 8. Testing timing without falling into conclusion traps

Testing must verify both **functional correctness** and observable discrepancies. Measuring a few runs does not prove constant time, because runtime latency depends on scheduling, caches, GC, DB, networks, and external services.

### 8.1. Groups to measure

Measure in staging or an authorized test environment:

- Account exists, **wrong** password.
- Account **does not exist**, same-length password.
- Account with legacy hash/old cost, wrong password.
- Locked, disabled, or SSO account, wrong password.
- Invalid hash or missing pepper/KMS (in fault-injection tests).
- **Correct** password, with and without rehash; this branch may legitimately differ, yet internal state leaks still require evaluation.

Within each group, keep input lengths and environment steady, take many samples, inspect **distributions**, p50/p95/p99, and shifts under varying loads rather than comparing a single mean. Never assert a branch is safe merely because HTTP bodies match or averages look close.

### 8.2. Measuring at two layers

**Function layer:** measure lookup, password KDF, pepper retrieval, and key branches separately to locate where differences arise. That enables fixing root causes.

**API layer:** measure end-to-end timing under representative network/load conditions. A single verify function may look uniform while the endpoint still diverges due to DB, caches, or sessions; conversely, network noise can hide an issue in short tests without removing the vulnerability.

Never run automated mass email-probing tools against third-party environments. Account enumeration testing must stay within authorized scope and test accounts.

### 8.3. Illustrative internal Python measurement

Measuring the branches of `check_password_step` itself in a development environment:

```python
from statistics import median
from time import perf_counter


def measure_local(stored_hash: str | None, candidate: str, runs: int = 8):
    durations_ms = []
    for _ in range(runs):
        start = perf_counter()
        check_password_step(stored_hash, candidate)
        durations_ms.append((perf_counter() - start) * 1000)
    return {
        "median_ms": round(median(durations_ms), 2),
        "min_ms": round(min(durations_ms), 2),
        "max_ms": round(max(durations_ms), 2),
    }


print("known/wrong:", measure_local(real_hash, "wrong-demo"))
print("unknown:", measure_local(None, "wrong-demo"))
```

This is purely an **illustration of observation**, not a sufficient test to prove exploitability or constant-time properties. Eight measurements can fluctuate widely and ignore concurrent load. When informing security policy decisions, design fuller experiments with resource metrics and statistical evaluation under the threat model.

## 9. Operational trade-offs: reducing timing leaks while avoiding DoS

Argon2id or scrypt verification deliberately consumes RAM and CPU. Dummy verification makes **every request for a non-existent identifier** pay for an expensive KDF. An attacker can send floods of random identifiers, forcing the service to pay computation costs for fake accounts.

Thus, you cannot simply add dummy verification and declare the issue fully solved. You need a policy serving two goals:

1. **Reduce large timing differences tied to account status.**
2. **Ensure total KDF workload remains bounded and serviceable.**

Commonly combined measures:

- Rate limit by IP, normalized account identifier, device signals, and behavior; avoid relying solely on one easily rotated key.
- Bound request size, password length, and concurrent hashing tasks; use bounded queues and appropriate timeouts.
- Isolate CPU/RAM-heavy hashing from other workloads where feasible; monitor instance health and latency.
- Generic error messages and response controls across login as well as “forgot password”, account creation, and email verification.
- MFA and phishing-resistant mechanisms where appropriate, plus session and reset-token protections.

**Do not rely on `sleep(random)` as the sole defense.** Adding latency can degrade UX, fail to remove underlying differences, and facilitate DoS; a large enough sample set can still expose differences. Likewise, you cannot simply “sleep to exactly X ms” and treat the whole endpoint as constant-time when threshold overruns, queuing, or network variance occur.

### Distinguishing timing security from password security

Even an API with nearly uniform branches might still use raw SHA-256 for passwords; if the database leaks, attackers will crack them rapidly **offline**. Conversely, a database using strong Argon2id can still leak its user list via endpoint timing.

Both threats must be solved **concurrently using different controls**:

```text
Attacks against a database dump:
  hard-to-guess passwords + unique salt + KDF with appropriate work factor

Attacks against the authentication API:
  limit branch differences + generic responses
  + rate limits + MFA + session and resource management
```

## 10. Design scenario and self-check questions

A learning platform has 70,000 accounts. Cohort A was created years ago with low-cost bcrypt; cohort B uses Argon2id at current cost. The login endpoint:

```text
If email missing: return 401 immediately.
If email exists but locked: return 401 immediately.
If email exists and unlocked: verify stored hash.
If verify succeeds and rehash needed: generate new hash, save to database.
Return response per outcome.
```

A developer adds `hmac.compare_digest()` at one verifier comparison point and concludes: “The endpoint is now constant-time, with no account enumeration possible”.

### Analysis

That conclusion is **unfounded**:

- Both the “email missing” and “locked” branches **skip the KDF**, while active accounts run bcrypt/Argon2id. `compare_digest` at the end does not equalize those branches.
- Account cohorts have different costs, so latency can depend on **algorithm and record age**.
- Rehashing occurs only on valid verification; consider load impact and permissible outcome disclosure rather than treating it as non-existent account proof.
- Dummy verification can narrow the gap between “missing account” and “existing account”, though costs must be bounded against login bots and locked/SSO branches must be handled per threat model.
- Evaluate **HTTP codes, bodies, response sizes, error messages, retries, and end-to-end timing** together, not a single comparison call.

### Exercises

1. Redraw every branch of the endpoint and annotate which branches hit the database, bcrypt, Argon2id, pepper/KMS, or rehash.
2. Identify which information callers **are allowed** to learn and which must be kept hidden.
3. Design a dummy-verify path for non-existent accounts that **never** grants a session even if a dummy hash accidentally verifies true.
4. For locked or SSO-only accounts, how would you choose to narrow the discrepancy? Explain the resource cost of your choice.
5. Why does a current-cost Argon2id dummy not give legacy-cost bcrypt identical latency?
6. Build a functional and timing test suite in staging, measuring cohorts with matching password lengths under load bounds.
7. Propose a migration path from legacy hashes to Argon2id without altering original passwords prior to verification and without overwriting concurrent password changes.

### Self-check questions

- Which step's timing difference does `hmac.compare_digest()` address, and which steps does it not?
- Why is returning the same message “Invalid login credentials” not enough to stop account enumeration?
- Why must a new dummy password hash **not** be generated on every missing-account request?
- What factors prevent two Argon2id verify calls from always taking the exact same time on a real system?
- When encountering a malformed hash, should you iterate through every algorithm/cost until something works?
- Why can an endpoint not claim to be “constant-time” from a few average measurements?
- When balancing timing-leak reduction against DoS prevention, which resource-protection mechanisms are needed?
- What is the difference between **online** account enumeration defenses and **offline** password hash protection if a database is breached?

**Key takeaway:** timing leaks can arise from **application branching**, not only verifier comparison. Use password hashing library verify APIs and `compare_digest` where appropriate, yet also evaluate non-existent, locked, SSO, legacy-hash, pepper/KMS, and rehash branches. Dummy verification can shrink large gaps but **does not guarantee API-wide constant-time** and increases resource costs. Sound protection requires threat-model-driven testing, load controls, generic responses, MFA, and password hashing with proper salts and work factors.

### References

- MITRE, [CWE-208 — Observable Timing Discrepancy](https://cwe.mitre.org/data/definitions/208.html) — classification of observable timing-discrepancy weaknesses.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — generic error messages, anti-enumeration, and login protection.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, password hashing algorithms, and upgrades.
- Python, [`hmac.compare_digest()`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — comparing authentication data to reduce content-based timing leaks.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id algorithm, parameters, and resource costs.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication and password storage guidance.
