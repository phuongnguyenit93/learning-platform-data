# Distinguishing wrong passwords from system errors

A failed login request **does not necessarily mean the user entered the wrong password**. The password may mismatch the stored hash, yet the system might also fail to read the database, encounter a corrupted hash, lack support for a legacy format, run out of memory running Argon2id, or fail mid-verification. These situations require **different** handling, monitoring, and recovery.

The lesson **"Distinguishing wrong passwords from system errors"** belongs to the **Password Verification** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its focus is establishing clear boundaries between **password verification outcome**, **authentication component operational failures**, and **safe public responses**. The material applies to systems storing hashes with Argon2id, bcrypt, scrypt, or PBKDF2 using appropriate salts and costs, while covering hash upgrades and defending login flows against online/offline guessing.

> **Most important principle:** Distinguish causes **internally** to act accurately, yet **never disclose sensitive details** about accounts, algorithms, hashes, or infrastructure to callers. When reliable verification is impossible, you must **deny session issuance** (*fail closed*).

## 1. What does password verification actually do?

At registration, an application creates a password hashing record from the **password**, a **per-record random salt**, and **cost parameters**. At login, the application receives the entered password, fetches the matching record, and verifies using the algorithm **recorded inside the stored hash**.

```text
REGISTRATION / PASSWORD CHANGE
  password -> password KDF with fresh salt and current cost
           -> store algorithm | params | salt | hash

LOGIN
  enter login + password
          |
          v
  load controls and fetch hash record
          |
          v
  verify(password, stored encoded_hash)
          |
          +-- MATCH ---------> continue account policy / MFA
          |
          +-- MISMATCH ------> reject: invalid credentials
          |
          +-- VERIFY ERROR --> reject: verification fault needing ops handling
```

**Do not** call `hash(password)` with a fresh salt and compare the new hash string directly against the old string: with a fresh salt, two strings typically differ even when the password is right. Use the library's `verify` function or a vetted verification workflow using the **stored salt/parameters/algorithm**.

Password hashing differs from **general encryption**: the system does not decrypt the hash into a password for comparison. If a copy of the hash database leaks, attackers can still test passwords **offline**; API rate limiting cannot stop guesses on their own hardware. Hence Argon2id/scrypt or approved KDFs, unique salts, work factors, and rehash plans are essential; meanwhile, the login path must properly manage **outcomes** and **errors**.

## 2. Three state layers that must not be merged into one

Design internal APIs with three distinct semantic groups:

1. **Secret check outcome:** whether the password matches or mismatches the hash, given a valid, verifiable record.
2. **Ability to perform the check:** whether storage, data format, KDF library, and resources are functioning normally.
3. **Final authentication decision:** after a password matches, whether the account is allowed to sign in, passed MFA, and can receive a session.

**A correct password** is only one prerequisite for issuing a session; it does not mean the account is active, cleared MFA, or passed risk checks. Conversely, **failing to read a hash** does not prove the password is wrong.

### 2.1. Server-side outcome classification table

| Situation | Recommended internal status | Can wrong password be inferred? | Handling direction |
| --- | --- | --- | --- |
| Account exists, valid hash, `verify` reports no match | `PASSWORD_MISMATCH` | **Yes**, against verified record | Deny, apply anti-guessing controls; do not rehash |
| Account not found | `ACCOUNT_NOT_FOUND` | **No**: no record to check | Deny credentials; avoid leaking account existence |
| Hash has bad syntax, truncated, or corrupted | `HASH_INVALID` | **No** | Deny, trigger data/migration alert; never silently reset hash |
| Algorithm/version disallowed | `SCHEME_UNSUPPORTED` | **No** | Deny, check migration policy or require safe reset |
| KDF library failed to execute verify | `VERIFY_EXECUTION_ERROR` | **No** | Deny, log safe error code and investigate |
| DB unreadable, timeout, or connection lost | `CREDENTIAL_STORE_UNAVAILABLE` | **No** | Deny, bounded retry at proper layer and handle incident |
| Out of RAM/CPU, worker overload, or resource limit | `AUTH_CAPACITY_ERROR` | **No** | No session; bound concurrency, protect service |
| Account disabled/locked by policy | `ACCOUNT_NOT_ELIGIBLE` | **Not synonymous** with wrong password | Enforce account policy and respond appropriately |
| Password valid, MFA or extra challenge required | `ADDITIONAL_AUTH_REQUIRED` | **No** | Do not issue full session; proceed to next auth step |
| Password valid and all conditions satisfied | `AUTH_SUCCESS` | No | Issue policy-compliant session; evaluate rehashing old hash |

**Never use a single Boolean `login_ok` to represent every step.** A function returning `False` on any error blinds the system to the difference between password-guessing attacks and a DB outage; operations might wrongly lock accounts, delay incident detection, or recover improperly.

## 3. Opposing goals: rich internal distinction, consistent external responses

Attackers must not learn whether an account exists, uses bcrypt or Argon2id, holds a broken hash, or triggers MFA through endpoint messages before sufficient authentication proof exists.

Sample response for both **non-existent username** and **password mismatch**:

```text
HTTP 401 Unauthorized
{
  "code": "INVALID_CREDENTIALS",
  "message": "Invalid login credentials."
}
```

Never return:

```text
"Email does not exist in the system."
"This account uses legacy bcrypt."
"Password is correct, but the hash is corrupted."
"Incorrect password for user alice@example.com."
```

In **internal event logging**, still record the exact error class—such as `PASSWORD_MISMATCH`, `ACCOUNT_NOT_FOUND`, `HASH_INVALID`, or `DB_TIMEOUT`—with appropriate access controls and data restrictions. **Generic public messaging does not mean hiding root causes from operations.**

### 3.1. Should you return HTTP 503 when the DB fails?

In many systems, genuine authentication-infrastructure unavailability should map to **HTTP 503 Service Unavailable** (or an appropriate 5xx code) with a generic message like "Temporarily unable to process login, please try again later." This keeps clients from thinking "my password is definitely wrong," avoids unnecessary password-reset loops, and aids incident monitoring.

Even so, weigh **account enumeration risk**. If only one account has a broken hash and the endpoint returns 503 for that account yet 401 for non-existent names, that discrepancy exposes account existence. Designs should therefore simultaneously:

- Keep responses and error codes **identical** for non-existent usernames and ordinary password mismatches.
- Exclude internal reasons, hash identifiers, algorithm names, or specific account statuses from 5xx messages.
- Evaluate data errors **affecting only a single account**: responses may need normalization or routing through non-enumerating recovery; **internal** classification must remain a data error, never overwritten as a mismatch.
- For **widespread system outages**, return a consistent temporary outage message, controlled retry guidance, and service-level observability.

No single HTTP code table solves every architecture; invariant rules are **never issue sessions when unable to verify**, **never leak sensitive data**, and **never lose internal error signals**.

### 3.2. Distinguishing common API responses

| API-layer outcome | Example public response | Notes |
| --- | --- | --- |
| Missing account or password mismatch | `401` + `INVALID_CREDENTIALS` | Identical message, limit returned details |
| Request throttled by anti-abuse policy | `429` + generic retry message when suitable | Design limiters to avoid leaking accounts via differing thresholds |
| Unserviceable due to auth infrastructure | `503` + `AUTH_TEMPORARILY_UNAVAILABLE` | No DB/host error details; avoid account-specific differences |
| Password valid but MFA needed | Transition to safe state/challenge | No full session yet; never disclose before verifying first factor |
| Authentication complete | Issue session/tokens per workflow | Only after all conditions and account status checks |

Avoid returning "Account is locked" on arbitrary username submissions if that leaks account status. Use notification channels, recovery flows, or owner-authenticated UIs per your product security model.

## 4. Verification errors across password hashing algorithms

Error classification must reflect **actual library API behavior**, never guesses like "returning `False` always means wrong password."

| Algorithm/library | When password mismatches | Errors to distinguish |
| --- | --- | --- |
| **Argon2id / `argon2-cffi`** | `PasswordHasher.verify` typically raises `VerifyMismatchError` | `InvalidHashError` for invalid hashes; `VerificationError` or resource faults for other verify issues |
| **bcrypt / checkpw libraries** | `checkpw` API typically returns `False` | Malformed hash, wrong input type, library/allocation failure; specifics depend on version |
| **scrypt / `hashlib.scrypt`** | Function returns **bytes**; app derives with stored salt/params and compares | Invalid parameters, memory limits, data errors, missing salt, or mis-encoded hash |
| **PBKDF2 / `hashlib.pbkdf2_hmac`** | Function returns bytes; app compares digests safely | Unsupported PRF, invalid iterations/inputs, missing record metadata, or resource faults |

With low-level scrypt/PBKDF2 APIs, if derivation **fails to run**, that is a **verification error**, not a password mismatch. Only after successful derivation with valid configuration and a non-matching digest comparison should you conclude the password mismatches the record.

### 4.1. Using the right comparison API

When a library provides `verify(encoded_hash, password)`, call that API directly. With byte-returning KDF APIs, after checking length and format, use a proper API like `hmac.compare_digest(candidate, expected)`. It avoids unnecessary timing discrepancies from custom comparison loops.

**Do not:**

- Compare a newly generated hash (with a fresh salt) against the old hash.
- Conclude digests mismatch when salt decoding failed or password encoding was wrong.
- Catch `Exception` and return `False` at the library boundary, hiding all errors from monitoring.
- Try MD5 or a weak algorithm as a "fallback" when Argon2id errors.

## 5. Python example: explicit Argon2id error classification

Example using `argon2-cffi` (`python -m pip install argon2-cffi`). We separate **password verification outcome** from **format errors** and **execution errors**. This illustrates the adapter layer; it is not an HTTP endpoint and omits DB/rate limiting.

```python
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class PasswordCheck(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    VERIFY_FAILURE = auto()


# Configuration illustrative only; benchmark in real deployment environment.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB, i.e. 64 MiB per hash
    parallelism=1,
    salt_len=16,
)


def check_argon2id(password: str, stored_hash: str) -> PasswordCheck:
    if not isinstance(stored_hash, str) or len(stored_hash) > 512:
        return PasswordCheck.INVALID_HASH

    # Preliminary identification only. Production needs a version/parameter
    # allowlist, record integrity protection, and resource bounds
    # BEFORE executing heavy KDFs.
    if not stored_hash.startswith("$argon2id$"):
        return PasswordCheck.INVALID_HASH

    try:
        # API reads salt and parameters embedded in stored_hash.
        hasher.verify(stored_hash, password)
        return PasswordCheck.MATCH
    except VerifyMismatchError:
        # Only this exception indicates password failed to match a valid hash
        # under the library's error hierarchy.
        return PasswordCheck.MISMATCH
    except InvalidHashError:
        return PasswordCheck.INVALID_HASH
    except VerificationError:
        # Covers other verification errors besides mismatch; observe internally.
        return PasswordCheck.VERIFY_FAILURE
    except (MemoryError, OSError):
        return PasswordCheck.VERIFY_FAILURE


def demo() -> None:
    fake_password = "sample-only-do-not-use-for-real-accounts"
    stored = hasher.hash(fake_password)  # library generates fresh salt

    assert check_argon2id(fake_password, stored) is PasswordCheck.MATCH
    assert check_argon2id("wrong-password", stored) is PasswordCheck.MISMATCH
    assert check_argon2id(fake_password, "not-a-phc-string") is (
        PasswordCheck.INVALID_HASH
    )


# Run demo only in a test environment with adequate resources.
```

**Critical detail:** `VerifyMismatchError` inherits from `VerificationError` in common versions of `argon2-cffi`. Therefore, the **mismatch catch clause must precede** `VerificationError`; reversing their order misclassifies wrong passwords as execution failures. Similarly, verify exception inheritance whenever upgrading libraries and test against pinned versions.

The example intentionally rejects formats other than Argon2id; systems migrating from bcrypt/scrypt/PBKDF2 need a dispatch layer allowing only **approved formats** and calling the **right verifier** for each. Avoid writing a full custom PHC parser merely to inspect metadata, and never treat `startswith` alone as protection against excessive costs.

**Unexpected exceptions** (such as programming bugs) must be caught at the **request/service boundary** to prevent session issuance and flag an internal fault, never falling into the "wrong password" branch. Avoid logging local variables holding `password` or `stored_hash` when reporting errors.

### 5.1. Why return status codes rather than raw exception details?

Exception objects can carry library internals, input data, or server details. Propagating raw exceptions to the HTTP layer or telemetry easily leaks hashes, accounts, or config paths. The adapter layer should emit only **controlled status enums**, while diagnostic events stay within safe operational bounds.

Separation of responsibilities example:

```text
check_argon2id:
  MATCH / MISMATCH / INVALID_HASH / VERIFY_FAILURE
         |
         v
authentication service:
  account lookup, limiter, policy, MFA, session
         |
         v
HTTP handler:
  map outcome to non-disclosing public response
         |
         v
monitoring:
  event_code + correlation_id + metrics; no passwords/hashes
```

## 6. Service layer: never confuse missing accounts with password mismatches

A missing account is a **lookup result**, not a verification reporting a wrong password. From the user's perspective, both normally yield the **same response**; operationally, they are two separate events.

Logic flow model:

```python
from enum import Enum, auto


class AuthDecision(Enum):
    SUCCESS_READY = auto()     # only when all other conditions pass
    INVALID_CREDENTIALS = auto()
    TEMPORARILY_UNAVAILABLE = auto()
    FURTHER_AUTH_REQUIRED = auto()
    RATE_LIMITED = auto()


def decide_after_password_check(check: PasswordCheck) -> AuthDecision:
    if check is PasswordCheck.MATCH:
        # Must still check account status and MFA in higher layers.
        return AuthDecision.SUCCESS_READY
    if check is PasswordCheck.MISMATCH:
        return AuthDecision.INVALID_CREDENTIALS
    # INVALID_HASH and VERIFY_FAILURE are NOT mismatches.
    return AuthDecision.TEMPORARILY_UNAVAILABLE
```

This model illustrates status mapping and **cannot be called directly to issue sessions**. A full service layer must query the DB, recognize missing accounts, enforce account status, run MFA steps, check attempt counts, bound resources, and mint tokens securely. Specifically, error handling for account-specific broken hashes must be evaluated against **account enumeration** risks as noted in section 3.

### 6.1. Login orchestration pseudocode

```text
function authenticate(login, password):
    validate_request_shape_and_size()

    if rate_limit_exceeded(login, request_context):
        return RATE_LIMITED

    try:
        record = credentials_repository.find(login)
    except database_unavailable_or_timeout:
        internal_event("CREDENTIAL_STORE_UNAVAILABLE")
        return TEMPORARILY_UNAVAILABLE

    if record is None:
        # To balance timing if needed, may run a tightly resource-bounded
        # dummy verify; never authenticate.
        internal_event("ACCOUNT_NOT_FOUND")
        return INVALID_CREDENTIALS

    if record.hash_scheme not in APPROVED_SCHEMES:
        internal_event("SCHEME_UNSUPPORTED")
        return TEMPORARILY_UNAVAILABLE

    check = verify_using_exact_scheme(
        record.hash_scheme, record.encoded_hash, password
    )

    if check == MISMATCH:
        internal_event("PASSWORD_MISMATCH")
        return INVALID_CREDENTIALS

    if check in {INVALID_HASH, VERIFY_FAILURE}:
        internal_event(safe_code_for(check))
        return TEMPORARILY_UNAVAILABLE

    if not account_is_eligible(record):
        internal_event("ACCOUNT_NOT_ELIGIBLE")
        return policy_denial_without_enumeration()

    if requires_additional_factor(record):
        return FURTHER_AUTH_REQUIRED

    # Only here have the password and relevant policies been checked.
    # If rehashing, avoid races with concurrent password changes.
    maybe_rehash_after_success_with_conditional_update(record, password)
    verify_current_account_and_credential_version_if_needed()
    return issue_session_safely()
```

**Never write `except: return INVALID_CREDENTIALS` to swallow all errors.** That turns DB outages, corrupted records, and KDF faults into "user typed the wrong password," obscuring root causes, potentially triggering unwarranted account lockouts, and silencing incident monitoring.

## 7. System errors commonly mistaken for wrong passwords

### 7.1. Database unreachable

If the DB fails to read a record, **there is no proof the password mismatched**. Fail authentication safely while logging internal operational status `CREDENTIAL_STORE_UNAVAILABLE`. Returning a temporary unavailability notice keeps users from fruitlessly retrying or resetting passwords.

Retries in the DB layer must have **bounded counts, deadlines, and proper backoff**; never loop endlessly and tie up workers. Never blindly rely on stale cached hashes to "allow logins" when the source of truth is unreachable, because the account may have changed passwords or been disabled.

### 7.2. Corrupted or truncated hash record

For example, the DB previously used `VARCHAR(60)`, just large enough for bcrypt, and later wrote longer Argon2id PHC strings without widening the column. Truncated strings cause the library to reject the format.

This is a **data/serialization fault**, not proof of a wrong password. Never "fix" it by editing hash prefixes, guessing salts, or hashing the unverified password just submitted. Scope the affected records and use a safe account recovery workflow when needed.

### 7.3. Hash uses legacy algorithm or parameters

Sometimes systems hold bcrypt, PBKDF2, and Argon2id together. You cannot pass every record to Argon2id's `PasswordHasher.verify` and treat exceptions as wrong passwords.

Identify formats reliably and invoke the **exact approved legacy verifier**. If a format is too weak or no longer supported, direct users through a **password reset** instead of guessing formulas or silently falling back to MD5.

### 7.4. KDF out-of-memory or timeout

Argon2id and scrypt can demand substantial RAM per hash; under high concurrency, an instance can OOM or build long queues. When `verify` fails to finish, **never conclude mismatch** and **never issue a session**.

Bound concurrent hashing work, enforce rate limiting and admission control, budget resources, and track p95/p99 latency and memory errors. Never automatically **lower the work factor** for a subset of users under overload; that weakens new hashes and creates inconsistent policies.

### 7.5. Inconsistent Unicode or encoding

A password with diacritics can produce different UTF-8 byte sequences if registration and login apply different normalization. Likewise, calling `strip()` or lowercasing in one path can cause a mismatch even when users type identically.

Here the KDF **genuinely reports a mismatch on the current bytes**, yet the root cause is an **input-transformation policy bug**, not users forgetting passwords. Catch such bugs with testing and safe observability rather than logging plaintext passwords to "compare."

## 8. Response timing and account enumeration risk

If an account exists, Argon2id verification takes noticeable time; if it does not exist, the DB returns right away. Attackers can measure repeated probes to guess which accounts exist, even with identical error text.

### 8.1. Dummy verification for non-existent accounts

One option to consider is checking a **pre-generated valid dummy hash** against the submitted password when an account does not exist, reducing timing gaps. The dummy hash belongs to no real account and **must never produce a valid session**, even in the inconceivable event of a match.

However:

- Every dummy verify also consumes CPU/RAM, making it a **DoS vector** unless requests and concurrency are bounded.
- Timing disparities also arise from DB queries, caches, locks, network, account policies, and other steps; a dummy verify **does not make the entire endpoint constant-time**.
- Never generate a **new** dummy hash on every login attempt, which burns extra hashing cost and adds latency jitter; use a designed, benchmarked approach.
- For accounts with malformed hashes, avoid paths signaling "record exists" through distinct timing or status codes.

**Do not promise that every login request takes identical time down to the microsecond.** Evaluate observable risk, limit repeated probing by attackers, control load, and keep public responses minimal.

### 8.2. Never trigger account lockouts blindly

If the system increments `failed_password_attempts` after **every** error, DB timeouts, corrupted hashes, or OOMs look like repeated wrong-password attempts—causing mass lockouts during an outage.

Update **input-driven authentication failure** counters only per designed policy. Infrastructure outages belong in dedicated **operational error counters**. Anti-credential-stuffing and rate-limiting rules still need to cover all load-generating requests, without equating **suspicious traffic** with **a proven wrong password**.

## 9. Logging, metrics, and alerts: details in the right place

Systems need enough signal to separate password-guessing attackers from library/DB failures, yet **must never log passwords, encoded hashes, hash-accompanying salts, peppers, or tokens** in logs or traces.

Safe server-side event example:

```json
{
  "event": "authentication_password_check",
  "outcome": "VERIFY_FAILURE",
  "component": "password_verifier",
  "reason_code": "KDF_EXECUTION_ERROR",
  "correlation_id": "request-example-73",
  "latency_ms": 248
}
```

The payload above is **mock data**; it contains no email, username, password, or hash string. When correlating events to accounts, use access-controlled internal IDs or designed pseudonymous identifiers rather than emitting direct PII into broad telemetry pipelines.

### 9.1. Separate security metrics from reliability metrics

| Group | Metrics | Actionable step |
| --- | --- | --- |
| Login security | `PASSWORD_MISMATCH`, `ACCOUNT_NOT_FOUND`, rate-limited request rates | Detect guessing, credential stuffing, anomalous activity |
| Data quality | `HASH_INVALID`, `SCHEME_UNSUPPORTED` by allowed format/version | Spot migration bugs, truncated columns, corrupted hashes |
| Availability | `CREDENTIAL_STORE_UNAVAILABLE`, `VERIFY_EXECUTION_ERROR`, timeouts, OOMs | Alert on DB/KDF outages, shed load, recover service |
| Performance | Verify latency p50/p95/p99, concurrent KDFs, RAM/CPU | Tune work factors and worker budgets |
| Upgrades | Legacy record counts, rehash rates, CAS/DB write errors | Track tech-debt burn-down and contention errors |

For metric labels, avoid usernames/emails that create **high cardinality** or leak user data. Restrict labels to **fixed error codes** and approved format families. On anomalous spikes, alerts must link to runbooks: inspect DB, library versions, resource limits, schemas, and recent config changes.

### 9.2. Never log stack traces carelessly

Traces can capture function arguments, local variables, request bodies, or hash data depending on APM/debug settings. Even if your log message omits passwords, an error-reporting plugin may still attach them. Scrub at the **data source**, disable sensitive-variable capture, control access/retention, and test periodically with dummy data.

## 10. Rehashing and errors occurring after a valid password

Once a password verifies, the app may detect the record uses an older cost. For example, `argon2-cffi` provides `check_needs_rehash(encoded_hash)`. When needed, the app builds a new hash using the **just-entered valid password**, a **fresh salt**, and current policy.

```text
verify with old hash --> MATCH
                          |
                          v
                     needs rehash?
                     /          \
                    no          yes
                    |            |
                check MFA/   hash(password) with fresh salt
                  policy         |
                    |        conditional DB update
                    |            |
                    +------------+
                          |
                  issue session when all conditions met
```

**Errors creating or writing the new hash** are **post-valid-password faults**, not `PASSWORD_MISMATCH`. Handling depends on architecture:

- If rehashing is a **best-effort enhancement** and the app still reliably confirms account status, credential version, and login policy remain valid, log the upgrade error and retry later; never claim the hash upgraded.
- If the error leaves the system **unable to confirm whether the current credential remains valid** (e.g., DB disconnect before checking freshness or contention against a password change), **deny session issuance** until authentication conditions are clear.
- When writing the new hash, use **compare-and-swap** against the old record. If the update fails because the account changed its password in another flow, never blindly continue trusting the old record.
- Never hash the entered password **unless verification succeeded**; never rewrite cost metadata in the old string while keeping the old digest.

This separation avoids telling users "wrong password" when they typed correctly yet rehashing or DB updating failed, while preserving **fail closed** behavior when final session prerequisites are uncertain.

## 11. Testing outcome and error classification

A suite testing only "right/wrong password" is not enough. Use **fault injection** to verify system errors never turn into wrong-password events or lead to session issuance.

| Test scenario | Expected internal outcome | Must not happen |
| --- | --- | --- |
| Right password, valid hash | `MATCH`, then check MFA/status | Issuing session before account controls |
| Wrong password, valid hash | `PASSWORD_MISMATCH` | Rehashing or issuing session |
| Non-existent username | `ACCOUNT_NOT_FOUND` | Leaking "this email exists / does not exist" inappropriately |
| Truncated Argon2id PHC string | `HASH_INVALID` | Counting as password mismatch and locking account |
| Bcrypt record passed to Argon2id adapter | `SCHEME_UNSUPPORTED` or format error per policy | Falling back to a fast hash |
| DB disconnected | `CREDENTIAL_STORE_UNAVAILABLE` | Issuing session from untrusted data or incrementing failed-password counter |
| KDF throws execution/OOM error | `VERIFY_EXECUTION_ERROR` | Turning into `MISMATCH` and hiding alerts |
| Account lacks completed MFA | `ADDITIONAL_AUTH_REQUIRED` | Issuing full session token |
| Rehash failed after valid verify | Dedicated upgrade error; decision per account state | Concluding password wrong or overwriting password change |
| Requests queuing under overload | `RATE_LIMITED` or appropriate capacity error | Creating unbounded hashing work |

### 11.1. Testing the Argon2id adapter with explicit states

```python
def test_password_check_outcomes() -> None:
    pwd = "only-test-phrase"
    encoded = hasher.hash(pwd)

    assert check_argon2id(pwd, encoded) is PasswordCheck.MATCH
    assert check_argon2id("other-password", encoded) is PasswordCheck.MISMATCH
    assert check_argon2id(pwd, "broken") is PasswordCheck.INVALID_HASH

    # To test VERIFY_FAILURE, use a test double/mock raising
    # VerificationError or MemoryError in the test environment.
    # Never induce a real OOM in an application runtime environment.
```

When testing the service layer, mock the repository to simulate timeouts/DB unavailable; use verifier test doubles to raise KDF faults; confirm **no session is created**, password hashes remain unchanged, and wrong-password counters do not increment on operational errors. Check both HTTP status codes and response bodies for existing vs non-existent accounts.

### 11.2. Evaluating application-layer side channels

Do not test message text alone. Compare flows across:

- HTTP status, JSON fields, headers, redirects, and frontend behavior.
- Latency distributions across multiple measurements (never a single data point).
- Rate-limit/lockout thresholds and generated notification emails.
- Behavior when hashes are corrupted, accounts disabled, or DB times out.

The goal is not making every request take strictly identical time; the goal is **minimizing exploitable account-enumeration signals** while keeping operational faults diagnosable.

## 12. Scenario exercises

### Scenario A: `except Exception: return False`

A `verify_password` function catches all exceptions and returns `False`. During a DB outage, the application shows "Incorrect password" and increments failed login counts.

**Analysis:** This is a design flaw. A database failure does not prove a password is wrong. The repository layer must return a distinct operational error; the service layer must deny sessions, emit metrics/alerts, and return a safe public response without locking accounts due to an outage.

### Scenario B: one account has a truncated PHC string

An app upgraded from bcrypt to Argon2id without widening its `VARCHAR(60)` column. A new account's encoded hash lost its tail. The server responds "wrong password" on every login attempt.

**Analysis:** A broken hash is a data incident and must be classified as `HASH_INVALID`, investigated in schema/ORM, and safely recovered. There is no way to reconstruct missing bytes by pasting arbitrary salts/digests, nor may an unverified password be rehashed to overwrite it.

### Scenario C: library reports memory error

A flood of wrong-password requests exhausts Argon2id RAM and verification fails to complete. The system logs everything as mismatches and locks out masses of accounts.

**Analysis:** Wrong. This is `AUTH_CAPACITY_ERROR` or `VERIFY_EXECUTION_ERROR`, with no valid comparison completed. Apply rate limits, cap hashing concurrency, use admission control, monitor memory/queues, and avoid incrementing failed-password counters as if passwords were proven wrong.

### Scenario D: 503 only for existing usernames

An attacker probes usernames. Missing names receive 401; an account with a corrupted hash receives 503. Even without specific text, the attacker notices the difference.

**Analysis:** Differing HTTP status codes can still leak account existence. Evaluate and unify responses where appropriate, route the incident to internal monitoring, never disclose account-specific causes publicly, and preserve internal error classification for operations.

### Scenario E: verify succeeded yet rehash failed

A user enters the right password, and then the system fails to write the new Argon2id hash because the DB rejects the conditional update.

**Analysis:** Cannot conclude the password is wrong. Determine the cause: was it just a best-effort upgrade failure or did the account change passwords/become invalid? If current state is uncertain, do not issue a session. If all other conditions are verified, defer the upgrade per design and log the upgrade error separately.

### Scenario F: migrating bcrypt records to Argon2id

A service adopts Argon2id and calls only `PasswordHasher.verify` across all accounts. Legacy bcrypt records raise exceptions and get counted as wrong passwords.

**Analysis:** The format is unsupported by the chosen verifier. Use an allowed-format dispatch layer, verify with the proper bcrypt library during transition, and rehash to Argon2id once the password matches. Disallowed legacy formats must go through a reset flow rather than arbitrary fallbacks.

## 13. Password verification design checklist

- [ ] Separate **password mismatch**, **account not found**, **invalid hash**, **KDF/DB/resource errors**, and **session issuance decision** into explicit states.
- [ ] In the adapter layer, conclude mismatch only when the verifier completes and reports non-match per API contract.
- [ ] Return sufficiently generic public responses to prevent account enumeration; never expose algorithms, hashes, salts, account states, or backend errors.
- [ ] Record infrastructure outages in separate metrics/alerts; never increment failed-password counters as verified bad guesses.
- [ ] When unable to verify reliably, **never issue a session**; never fall back to weak algorithms or stale cached data.
- [ ] Verify using the exact algorithm's API with **stored** salt and parameters; never re-hash with a fresh salt and compare strings.
- [ ] Support legacy schemes only within time-bound allowlists; reject malformed hashes and overload-inducing cost parameters.
- [ ] Enforce rate, concurrency, and input-size limits and DoS protections for CPU/RAM-heavy KDFs.
- [ ] Track `VerifyMismatchError`, format errors, and execution errors in `argon2-cffi` appropriately; test exception catch ordering.
- [ ] Protect against side channels via messages, HTTP statuses, latency, and limiter behavior without sacrificing internal error signals.
- [ ] Rehash only after a valid password, generating a fresh salt and writing conditionally; verify credential version before issuing sessions if races occur.
- [ ] Enforce MFA, account status, and risk policies before issuing full sessions.
- [ ] Never log passwords, hashes, peppers, tokens, or sensitive request bodies in logs/traces/error reports.
- [ ] Maintain tests for right/wrong passwords, corrupted hashes, DB down, KDF faults, rate limits, MFA, rehash races, and encoding/Unicode bugs.

**Conclusion:** In password verification, **"unable to sign in" is the outcome**, whereas **"wrong password" is only one of several causes**. Sound designs distinguish causes through internal states and telemetry, protect users with minimal public messages, and always **fail closed** when reliable checks cannot run. That operational layer is essential alongside salts, Argon2id/scrypt/bcrypt/PBKDF2, work factors, and hash upgrade policies to mitigate risks from both guessing attacks and system failures.
