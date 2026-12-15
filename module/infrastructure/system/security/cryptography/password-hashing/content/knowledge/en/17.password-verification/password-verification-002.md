# Hash comparison

In password verification, **hash comparison** is not simply "hashing the newly entered password and checking if the two strings match." A secure password hash record typically includes the **algorithm, cost parameters, unique salt, and derived output**. To verify accurately, the application must use the **exact algorithm, salt, and parameters that created that record**, then compare the result using an appropriate mechanism. In practice, with maintained password hashing libraries, you should call the **dedicated verification API** rather than re-implementing the process yourself.

This lesson belongs to the **Password Verification** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The goal is to understand hash comparison in login flows, distinguish one-way password hashing from decryptable encryption, see the role of salt and KDF cost in defending against offline guessing, practice secure comparison with **Argon2id, bcrypt, scrypt, and PBKDF2**, and know when hashes can be upgraded without corrupting data or opening login vulnerabilities.

> **Core principle:** **Never store or compare plaintext passwords**, never generate a new salt to check an old hash, and never compare security-sensitive outputs with a naive string comparison if you must handle derived bytes manually. Prefer libraries with `verify()` or `checkpw()`; only use near-constant-time comparison functions like `hmac.compare_digest()` when the protocol and library require the application to compare output bytes directly.

## 1. What does "hash comparison" actually check?

Suppose a user sets an original password `P`, and the system stores:

\[
H_{\mathrm{saved}}=\mathrm{KDF}(P,S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

Where:

- `KDF` is a dedicated algorithm such as Argon2id, bcrypt, scrypt, or PBKDF2.
- `S_saved` is a **per-record** salt, randomly generated when that record was created.
- `C_saved` includes cost parameters, algorithm version, variant, or required PRF.
- `H_saved` is the stored derived value. A practical storage string may encode all of the above into a single field.

At login, the user submits candidate password `P'`. The system needs to evaluate:

\[
H_{\mathrm{candidate}}=\mathrm{KDF}
(P',S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

\[
\mathrm{valid}=
\mathrm{SecureEqual}(H_{\mathrm{candidate}},H_{\mathrm{saved}})
\]

If the candidate is right, the corresponding derived output will match according to the library's mechanism. **There is no step to "decrypt the hash to recover the original password."**

```mermaid
flowchart TD
    A["User submits candidate password"] --> B["Look up authentication record"]
    B --> C["Read stored algorithm, version, salt, and cost"]
    C --> D["Run KDF / verify candidate with stored metadata"]
    D --> E{"Verification result?"}
    E -->|Mismatch| F["Generic login error + abuse controls"]
    E -->|Match| G["Check MFA, account status, session policy"]
    G --> H["Upgrade hash if needed; issue policy-compliant session"]
```

**Distinguish two levels of conclusions:** "the entered password is correct" is only **one condition** for authentication. It does not mean the account is immediately allowed to log in: the account may be disabled, require MFA, exhibit anomalous login risk, or require a password reset.

## 2. Why can't you generate a new hash and compare strings?

A common mistake:

```python
# WRONG PSEUDOCODE: hash() usually creates a new random salt.
def wrong_verify(candidate, stored_hash):
    newly_generated_hash = password_hasher.hash(candidate)
    return newly_generated_hash == stored_hash
```

With a per-record salted KDF, two calls to `hash()` on the **same password** normally produce **two different strings**, because the library draws a fresh random salt:

```text
At registration: hash("secret", salt_A, params) -> H_A
At buggy login:  hash("secret", salt_B, params) -> H_B

salt_A != salt_B => H_A usually differs from H_B
```

This is **not a bug** in the hash: it is an intentional property so that the same password across two records does not produce the same output, thereby limiting shared precomputed tables or reusing one guess across multiple accounts.

| Operation | Which salt is used? | Notes |
| --- | --- | --- |
| Account registration | **New salt** from CSPRNG | Stored alongside the hash record |
| Password change/reset | **New salt** | Creates a new authentication record |
| Login against stored record | **Stored salt** | Never call `hash()` to generate a different salt |
| Rehash after successful verify | **New salt** | Transitions to current cost/KDF policy |
| Checking if two accounts share a password | **Never compare two hashes directly** | Different hashes can result from different salts; do not collect passwords outside authentication |

Thus, the right approach is normally:

```python
# CORRECT API-LEVEL PSEUDOCODE: the library knows how to read metadata.
is_valid = password_hasher.verify(stored_hash, candidate_password)
```

**Not every library uses the same parameter order.** For instance, `argon2-cffi` typically accepts `verify(encoded_hash, password)`, whereas `bcrypt.checkpw(password_bytes, stored_hash_bytes)` takes the password first. Always follow the documentation for the exact library version in use.

## 3. Stored hashes typically contain everything needed to verify

Do not store raw output bytes assuming you will remember years later exactly how they were produced. Necessary information usually includes:

| Field | Why is it needed when comparing hashes? | Examples |
| --- | --- | --- |
| **Algorithm** | Select the right verifier | Argon2id, bcrypt, PBKDF2-HMAC-SHA256, scrypt |
| **Variant/version** | Preserve verification behavior for historical data | Argon2id `v=19`; historical bcrypt prefixes |
| **Salt** | Reproduce the derivation specific to the record | 16 random bytes encoded in the string |
| **Cost** | Exact rounds, RAM, lanes, or KDF parameters | Argon2id `m,t,p`; bcrypt cost; PBKDF2 iterations |
| **Output length/PRF** | Avoid comparing data from different schemes | PBKDF2 `dkLen`, HMAC-SHA256 |
| **Hash output** | Reference value for comparison | Stored tag/derived key |
| **Key ID if using pepper** | Select the right protecting secret for the scheme | Pepper version in secret manager/KMS |

For example, Argon2id is commonly represented as a PHC-formatted string with the structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<tag-encoded>
```

The string above is only a **template**, not a real verifiable hash. Here `m` is typically in **KiB**; `t` is the number of passes; `p` is the number of logical lanes. The `verify()` library parses the stored string to apply the right parameters. Do not split the string on `$` and re-implement the algorithm yourself when an existing API already handles the full format.

A bcrypt hash typically starts with a prefix like `$2b$12$...`. The string embeds cost and salt; bcrypt has historical compatibility differences across prefixes. PBKDF2 and scrypt may be stored by frameworks in custom formats; if defining a custom record, **define an explicit schema, validate strictly, and store full algorithm/cost/salt info**.

**Rule when raising policy:** hashes created with older parameters must still be verified **using the stored old parameters**. Never take current `m,t,p` or iteration counts, apply them to an old record, and conclude the password is wrong.

## 4. Near-constant-time comparison: preventing content-based leaks

Once the derived bytes have been computed, a naive comparison might stop immediately at the first mismatched byte:

```python
# Anti-pattern illustration; never use for authentication data.
def insecure_equal(a: bytes, b: bytes) -> bool:
    for x, y in zip(a, b):
        if x != y:
            return False
    return len(a) == len(b)
```

In some environments, execution time can depend on the **position of the first differing byte**. If an attacker can measure stable, sufficiently precise differences across repeated attempts, content-dependent timing leaks can yield useful information.

For derived bytes whose **type and length have already been validated**, if the application must perform the comparison step itself, Python provides:

```python
import hmac

expected: bytes = b"...fixed-length-derived-key..."
actual: bytes = b"...candidate-derived-key..."

# API example; the bytes values above are sample placeholders.
is_equal = hmac.compare_digest(actual, expected)
```

`hmac.compare_digest()` is designed to reduce timing leaks **based on byte contents** compared to naive comparison; certain properties like input type and length can still affect behavior/timing. Therefore, validate format and length beforehand. Do not interpret "constant-time compare" as meaning "the entire HTTP login request takes strictly constant time."

### When don't you need to call `compare_digest` manually?

When using **Argon2id `PasswordHasher.verify()`**, **bcrypt `checkpw()`**, or a trusted framework's `verify_password` API, **use that API**. Those libraries handle computation and comparison appropriately for the hash format, including salt and parameters. Re-hashing and comparing strings yourself, or trying to manually "constant-time" an algorithm that already provides a verifier, usually increases the risk of bugs.

### Constant-time compare does not prevent account enumeration on its own

Even with safe byte comparison, the login flow can still execute differently when:

- The username does not exist, so no KDF is run to verify.
- The account has a legacy hash or malformed hash requiring exception handling.
- The user requires MFA, the account is locked, or it is in a reset state.
- Records use different costs, resulting in different KDF runtimes.

These differences can **expose account existence or application state**. Combine generic error messages, rate limiting, monitoring, and sound branch handling; some systems use a **valid dummy hash** for non-existent accounts to reduce discrepancies, though DoS load must be evaluated and absolute constant time over the network cannot be promised.

## 5. Argon2id in practice: let the library verify stored hashes

Example using `argon2-cffi` in Python. The cost values merely **illustrate API usage**, not a guaranteed default configuration suitable for every server:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,        # Argon2id
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,        # Passes, NOT seconds
    parallelism=1,      # Logical lanes
)


def create_record(password: str) -> str:
    # A new random salt is generated by the library for the record.
    return hasher.hash(password)


def password_matches(record: str, candidate: str) -> bool:
    try:
        # Reads algorithm, salt, and parameters from THIS specific record.
        return hasher.verify(record, candidate)
    except (InvalidHashError, VerificationError):
        # Do not expose detailed record errors to the logging-in user.
        return False


record = create_record("demo-only-not-a-real-password")
assert password_matches(record, "demo-only-not-a-real-password")
assert not password_matches(record, "wrong-password")

new_record = create_record("demo-only-not-a-real-password")
assert record != new_record  # Salt for each new record typically differs.
assert password_matches(new_record, "demo-only-not-a-real-password")
```

**Key takeaways:**

1. `hash()` creates a **new** record with a new salt. `verify()` does not compare a newly generated string against the old one; it reads metadata from the stored hash string.
2. For malformed records or wrong passwords, the library may **raise exceptions**. Code must handle them per library version documentation and never expose stack traces or hashes in HTTP responses.
3. Distinguish **wrong password** from **data corruption or infrastructure errors** in secure technical logs. Never treat an exception as an excuse to accept login, fall back to a weak KDF, or leak internal state.
4. Latency and RAM per verify depend on `m,t,p` **in the record**. Under high concurrency, control CPU/RAM usage and abuse potential for DoS.
5. Real applications must also check account status, MFA, bot mitigation, login sessions, secure logging, and breached password management.

If the application uses another Argon2id library, function names and error-handling rules may differ. Do not assume Python examples apply verbatim to other languages or runtimes.

## 6. bcrypt in practice: call `checkpw`, do not compare hash strings

In bcrypt, the salt and cost are stored inside the library-formatted hash string. Typical verification:

```python
import bcrypt


def make_bcrypt_record(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("Input exceeds bcrypt's 72-byte limit")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))


def verify_bcrypt(password: str, stored_hash: bytes) -> bool:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        # Illustrates new bcrypt policy. Legacy data must
        # be handled separately; see the 72-byte limit below.
        return False
    try:
        return bcrypt.checkpw(password_bytes, stored_hash)
    except ValueError:
        return False


stored = make_bcrypt_record("demo-only-password")
assert verify_bcrypt("demo-only-password", stored)
assert not verify_bcrypt("wrong-password", stored)
```

**Critical bcrypt limitation:** many historical implementations process **at most 72 input bytes**, potentially silently ignoring the remainder; some newer versions raise an error when the limit is exceeded. 72 **bytes** is not 72 **characters**: Unicode characters can take multiple UTF-8 bytes.

When migrating old bcrypt data, **do not blindly apply hard rejection above 72 bytes across all accounts** if the system previously accepted and silently truncated inputs: legacy users could lose login access. Likewise, do not automatically rehash the **entire** >72-byte candidate password into Argon2id just because legacy bcrypt matched the **prefix**; the suffix may never have been verified. Evaluate the legacy scheme, verify compatibility, or require users to set a new password via a secure flow.

## 7. PBKDF2: when you must compare derived bytes manually

Not every library provides a high-level `verify()` function. When using Python's `hashlib.pbkdf2_hmac()`, the application must derive with the **exact salt, iteration count, PRF, and output length from the record**, then use `hmac.compare_digest()`.

The educational example below uses PBKDF2-HMAC-SHA256. The iteration count is an **illustrative value** only; base production settings on applicable guidance and benchmarks.

```python
import base64
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha256"
ITERATIONS = 600_000
SALT_LEN = 16
DK_LEN = 32


def make_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS,
        dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "iterations": ITERATIONS,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "dk_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_pbkdf2_record(candidate: str, record: dict) -> bool:
    # Accept only records retrieved from a controlled store.
    # In production: validate schema, types, and cost bounds first.
    if record.get("scheme") != SCHEME:
        return False

    try:
        iterations = record["iterations"]
        if type(iterations) is not int:
            return False
        # Illustrative bounds to prevent invalid records from causing overload.
        if not (100_000 <= iterations <= 2_000_000):
            return False
        salt = base64.b64decode(record["salt_b64"], validate=True)
        expected = base64.b64decode(record["dk_b64"], validate=True)
    except (KeyError, TypeError, ValueError):
        return False

    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8"), salt,
        iterations, dklen=DK_LEN
    )
    return hmac.compare_digest(actual, expected)


stored = make_pbkdf2_record("demo-only-not-for-production")
assert verify_pbkdf2_record("demo-only-not-for-production", stored)
assert not verify_pbkdf2_record("invalid-candidate", stored)
```

**Distinctions to note in the example:**

- `secrets.token_bytes(SALT_LEN)` runs only when **creating a new record**. During verification, the salt is **read from `salt_b64`** of the record.
- `actual` and `expected` byte sequences have identical length after validation; `compare_digest()` avoids content comparison that exits on the first mismatched byte.
- `iterations` is read from the **record**, as some accounts may still carry older settings. The accepted range in the example is an **illustrative policy**, not universally applicable to every legacy database.
- Malformed records must be safely rejected. Production applications must also validate input string size, password length, data types, and CPU limits before decoding or running the KDF.
- Never accept arbitrary `iterations`, `salt`, or `dkLen` from a client request. If a server accepts metadata with massive `iterations` or manipulated parameters, the endpoint can be forced into resource exhaustion.

**Proper comparison does not fix weak KDF configurations.** PBKDF2 with a per-record salt and `compare_digest` can still be guessed offline cheaply if the iteration count is too low. PBKDF2 mainly increases CPU work; Argon2id and scrypt add configurable memory costs.

## 8. scrypt: same verification rules, different cost parameters

With `scrypt`, the record must contain at least `salt`, parameters `N`, `r`, `p`, output length, and derived value. When verifying, use the exact parameters from the **stored record** and compare derived bytes with an appropriate API; never re-select salt or parameters from new settings.

```python
import hashlib
import hmac


def verify_scrypt(candidate: bytes, salt: bytes,
                  stored_key: bytes, n: int, r: int, p: int) -> bool:
    # Assumes inputs have already been validated and resource-bounded.
    actual = hashlib.scrypt(
        candidate, salt=salt, n=n, r=r, p=p,
        dklen=len(stored_key)
    )
    return hmac.compare_digest(actual, stored_key)
```

This example only illustrates comparison and is **not** a complete secure endpoint. In real applications, you must verify `n` is valid, bound `r,p` and memory/CPU, check salt and output lengths, handle library errors, and enforce total concurrency and operational limits. If hashes are stored in a framework-managed format, prefer the framework-provided **verifier**.

### Quick comparison across four algorithm families

| Algorithm | Preferred verification method | Data that must remain consistent |
| --- | --- | --- |
| **Argon2id** | Library `verify(encoded_hash, password)` API | Variant, version, `m,t,p`, salt, tag |
| **bcrypt** | `checkpw(password, stored_hash)` API | Prefix, cost, salt, input encoding rules, and 72-byte limit |
| **scrypt** | Framework verify API, or derive with exact params then `compare_digest` | `N,r,p`, salt, length, encoding, and RAM bounds |
| **PBKDF2** | Framework verify API, or `pbkdf2_hmac` then `compare_digest` | PRF/HMAC, iterations, salt, `dkLen`, and encoding |

## 9. Why comparing two password hashes across accounts is usually meaningless

Suppose accounts A and B share the **same original password**, yet each record has its own random salt:

```text
Password P -- KDF(P, salt_A, params_A) --> hash_A
Password P -- KDF(P, salt_B, params_B) --> hash_B
```

`hash_A` will typically differ from `hash_B` even for the same password. Therefore:

- **Different hashes do not prove different passwords.**
- **Identical hashes** may suggest that salt, parameters, or data were reused; investigate depending on design, without immediately assuming users share a password before checking metadata.
- Comparing hashes directly to detect **password reuse across accounts** is neither the goal nor a reliable method when each record has a unique salt.
- Using different algorithms/salts across applications does not stop credential stuffing if **plaintext passwords** leaked elsewhere.

The goal of `verify` is to answer: **does this candidate password match the record of the account being verified?** Not to measure "similarity" between hashes or compute how many password characters match.

## 10. On successful verification: rehash if the record is outdated

Costs and algorithms should be upgraded over time. An account might still hold an old bcrypt hash, PBKDF2 with few iterations, or Argon2id with low `m,t,p`. Users should not lose the ability to sign in simply because policy moved to new parameters.

Sound flow:

```text
Read account's record
    |
    v
Verify candidate using exact algorithm/salt/cost in record
    |
    +-- Invalid --> Keep record unchanged; apply abuse controls
    |
    +-- Valid   --> Check whether record needs upgrade?
                       |
                       +-- No  --> Continue authentication
                       |
                       +-- Yes --> Rehash the valid candidate password
                                     with new policy algorithm/cost
                                     and a FRESH SALT
                                 --> Conditionally update record
                                 --> Continue authentication
```

Orchestration example with `argon2-cffi`:

```python
def verify_then_maybe_upgrade(user, candidate):
    saved_record = user.password_hash

    if not password_matches(saved_record, candidate):
        return False

    if hasher.check_needs_rehash(saved_record):
        replacement = hasher.hash(candidate)  # Generates a new salt.
        password_records.replace_if_unchanged(
            user_id=user.id,
            old_record=saved_record,
            new_record=replacement,
        )

    return True
```

Here `password_records.replace_if_unchanged` is an **assumed application interface**, not a built-in `argon2-cffi` API. An atomic/conditional update is required so it does not overwrite a **concurrent password change**. `check_needs_rehash()` only evaluates **policy for a single Argon2 record**; when migrating from bcrypt/PBKDF2 to Argon2id, the application needs a dispatcher that verifies the corresponding legacy algorithm before creating the new record.

**You cannot generate a new hash of the original password solely from an old hash** by re-hashing `old_hash` and treating the upgrade as complete. When a verified user password is unavailable or a legacy scheme cannot be handled reliably, a **secure password reset workflow** is required.

If an old hash dump has already been stolen, rehashing current records **cannot revoke** old copies in an attacker's possession. Evaluate password reset requirements, session revocation, and user notifications based on incident severity.

## 11. Hash comparison is one step in a secure login flow

A sound design requires not only a correct `verify()` call, but also proper control over failure branches, resources, and sessions.

### 11.1. Classify results internally while keeping external messages appropriate

Different internal scenarios:

| Scenario | Security handling | User-facing response |
| --- | --- | --- |
| Account does not exist | Prevent username enumeration; limit login attempts and monitor | Generic credential error |
| Candidate password wrong | Increment counter/rate limit, do not issue session | Generic credential error |
| Corrupted/malformed hash | Deny verification, log secure technical incident, offer reset path | Do not reveal hash, algorithm, or error details |
| KDF resource failure | Deny or handle service failure gracefully; monitor CPU/RAM | Safe error response, never auto-accept |
| Password valid but MFA incomplete | Proceed to MFA step, do not grant full privileges | Prompt for additional verification step |
| Password valid but account disabled | Follow access policy, never bypass lock | Appropriate response limiting sensitive status probing |
| Password valid and hash needs upgrade | Rehash from valid candidate; write new metadata | Normally no technical change needs to be displayed |

Generic error messages do not require returning the exact same HTTP status in every protocol for every branch, but they must limit **exposing account identity/status** beyond product and policy needs.

### 11.2. Protecting KDFs from Denial-of-Service abuse

Password hashing is intentionally **CPU- and/or RAM-intensive**, particularly with Argon2id/scrypt. Without endpoint controls, bots can flood candidates forcing the server to perform massive amounts of expensive work.

Include:

- **Rate limiting** and anomaly detection across multiple signals, not just a single IP or username.
- **Limiting total concurrent KDF operations**, bounded queues, and graceful rejection under overload.
- Checking **record format and cost bounds** before executing the KDF. Never trust unchecked parameters or let client requests specify iteration or memory costs.
- Monitoring p50/p95/p99, RAM, CPU, bandwidth, OOMs, queue depth, and verify failure rates.
- Enforcing **input length** per policy without silently truncating passwords. Handle 72-byte compatibility on legacy bcrypt data.

### 11.3. Why MFA, passkeys, and session protection are needed

If an attacker already knows the right password via **phishing**, malware, or **credential stuffing**, `verify()` will return **true**. A strong password hashing algorithm cannot tell whether the person submitting the valid plaintext is the rightful account owner.

Therefore, sensitive accounts should support **MFA**, preferring phishing-resistant mechanisms like **passkeys/WebAuthn** where suitable. After verification, protect tokens, cookies, authorization, account recovery, and session revocation. Password verification is only part of the overall authentication decision.

## 12. Common hash comparison implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `hash(candidate)` and comparing with stored hash | Generates a new salt, usually **mismatches** even for right password | Call `verify` API or use stored salt/parameters |
| Comparing plaintext `candidate` to `stored_hash` | Violates verification protocol; leads to insecure workarounds | Always derive/verify via KDF |
| Using early-exit byte comparison in custom KDF | Can leak timing based on contents | Use library verifier or `compare_digest` on same-type/same-length outputs |
| Assuming `compare_digest` makes the entire HTTP flow constant-time | Differences remain in lookups, KDF costs, and account branches | Address enumeration, error policies, and load |
| Generating a new salt at verify time | Valid passwords fail | Extract salt from the password record |
| Using current cost to verify legacy records | Different output or error raised | Read legacy cost/algorithm from stored metadata |
| Not validating record/PRF/iterations | May accept malicious parameters causing errors/DoS | Allowlist, validate schema, and bound CPU/RAM |
| Failing to store salt or algorithm | Insufficient data to verify after config changes | Store standard hash string or complete metadata |
| Using `==` on derived outputs in custom code | Lacks timing-leak resistance during comparison | Use `compare_digest` with validated bytes |
| Treating parse/KDF errors as "password valid" | Critical **authentication bypass** | Fail closed, classify and monitor errors |
| Logging passwords or full hashes in debug logs | Leaks secrets or data useful for guessing | Log only correlation IDs and safe technical error codes |
| Rehashing before verify or re-hashing the old hash | Does not prove user knows original password | Rehash only from validly verified plaintext |
| Issuing session on password match while skipping MFA/status | Bypasses authentication and access controls | Separate verify as one step of auth flow |
| Not bounding concurrent KDF work | Bots can exhaust CPU/RAM | Rate limits, quotas, concurrency limits |

## 13. Practical scenario: three bugs in one endpoint

**Context:** Service A uses Argon2id with a unique random salt per record. A developer notices valid accounts failing to log in and replaces `verify` with:

```python
# PSEUDOCODE: three verification and security mistakes.
def login_bad(username, candidate):
    record = db.find(username)
    new_hash = password_hasher.hash(candidate)
    if new_hash == record.password_hash:
        return issue_session(username)
    return "user not found or password incorrect"
```

**Identify the issues:**

1. `hash(candidate)` may generate a new salt; why does comparing the new string with the old one usually fail?
2. If `db.find` returns no record, what happens and what information could responses/timing disclose?
3. If `issue_session` runs immediately on password match, what requirements could the application accidentally bypass?

**Analysis:**

- **Bug 1:** using the hash creation function instead of the verification function. To check, call `hasher.verify(record.password_hash, candidate)`. The verifier will use the record's exact salt and `m,t,p`.
- **Bug 2:** `record` may be `None`; accessing `record.password_hash` raises an exception, potentially causing a distinct 500 error for non-existent accounts. Account enumeration controls, generic error responses, attempt limits, and suppression of stack traces are required.
- **Bug 3:** verifying a password correctly **does not complete login by itself**. Required MFA, lock/permission statuses, risk policies, session protection, and anomaly monitoring must still be enforced.

**An improved architecture-level flow:**

```text
Rate limiting / request validation
             |
             v
Account lookup by normalized identifier
             |
             v
If valid record -> verifier with exact algorithm and metadata
If no record    -> handle anti-enumeration path appropriately
             |
             v
If invalid -> return generic error, log event without secrets
If valid   -> check account status and MFA/risk
             |
             v
If needed -> rehash with fresh salt and conditional update
             |
             v
Issue secure session per policy
```

Any timing mitigation for non-existent accounts must be **measured and load-evaluated**; never run an extremely expensive hash for every random username in a way that leaves the system vulnerable to DoS.

## 14. Checklist and self-check questions

### Implementer checklist

- [ ] Does the record contain enough **algorithm, version, salt, cost, hash** info for future verification?
- [ ] Does the login flow use a maintained library's **verify/checkpw API** when available, rather than hashing anew to compare strings?
- [ ] When using low-level PBKDF2/scrypt, does the app derive bytes using the **stored salt/parameters** and compare via `compare_digest` with validated types and lengths?
- [ ] Is there a consistent input password encoding policy (e.g., UTF-8) without silently trimming/truncating/normalizing?
- [ ] Have legacy bcrypt **72-byte limits**, prefixes, and potential silent truncation been checked?
- [ ] Are record metadata fields validated for format and cost bounds before computing KDFs?
- [ ] Do wrong-password, missing-account, corrupted-hash, and infrastructure errors **avoid creating bypasses** or leaking sensitive info?
- [ ] Are rate limits, concurrent KDF limits, anti-enumeration, telemetry, and safe logging in place?
- [ ] After a correct password, does the app still enforce MFA, account status, access controls, session issuance, and session management?
- [ ] Does rehashing happen **only after valid verification**, generating a fresh salt and saving new policy via conditional writes?
- [ ] Are registration/login tested with right/wrong passwords, Unicode, differing salts, legacy hashes, corrupted hashes, overload, and concurrent updates?

### Self-check questions

1. Why can calling `hash("abc")` twice and comparing strings return false even for the same password?
2. During verification, should you use a **new salt** or the **stored salt**? What about during password change or rehash?
3. What does `hmac.compare_digest()` improve over a byte loop that executes `return False` at the first mismatch? Does it guarantee every login branch is constant-time?
4. Why is Argon2id `hasher.verify(record, candidate)` generally better than manually deriving, splitting the PHC string, and comparing bytes?
5. Which fields of a PBKDF2 record must be preserved to accurately compute `derived_key` at login?
6. If a legacy bcrypt library truncates passwords at 72 bytes, what risk arises if all long candidates are automatically migrated to Argon2id?
7. If a hash record carries an enormous iteration count due to tampered data, how should the system handle it before running the KDF?
8. Why do different hashes not prove two accounts have different passwords?
9. Why is a correct password insufficient to issue a session if the account requires MFA?
10. When upgrading a KDF, can the old hash be used as input to produce a "new hash of the same password" without knowing the original password?

**Takeaway:** **hash comparison in password verification** means **verifying a candidate against the algorithm, salt, and parameters of the stored record**, not creating a new random hash and comparing two strings. Prefer library `verify()`/`checkpw()` calls, use `compare_digest()` properly when handling derived bytes yourself, validate metadata and resource limits, and rehash **only after successful verification**. Accurate comparison must live inside a login flow protected by anti-guessing controls, MFA/passkeys, session management, and a safe hash upgrade path.
