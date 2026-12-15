# Recompute with salt: verifying passwords using the exact stored parameters

## 1. Problem: checking a password without storing plaintext

In the **Password Verification** chapter, the lesson **"Recompute with salt"** explains the core mechanism of password-hashing-based login: when a user enters a candidate password, the system **recomputes the password hashing function using the salt and parameters of the stored record**, then compares the result safely.

The easiest point of confusion is two operations that look nearly identical yet have opposite requirements:

- **Creating a new password hash:** generate a **fresh random salt** and compute the password KDF with the current policy parameters.
- **Verifying a stored password hash:** use the **exact salt and parameters associated with that hash**. **Do not generate a new salt** to compare the newly produced output against the old digest.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this mechanism connects storing and verifying passwords against offline guessing, the distinction between password hashing and encryption, choosing **Argon2id, bcrypt, scrypt, and PBKDF2**, salt usage, cost tuning, hash upgrades, and securing the login flow.

After this lesson, you can:

1. Describe the recomputation process from candidate password, salt, algorithm, and cost stored in the credential.
2. Explain why two hashes of the same password with **two different salts** cannot be compared directly.
3. Choose the right library `verify`/`checkpw` API instead of inventing a comparison algorithm.
4. Demonstrate recomputation using PBKDF2 and safe digest comparison.
5. Handle format errors, encoding, oversized parameters, and account enumeration/DoS risks.
6. Distinguish verification using the **old salt** from **rehashing with a fresh salt** after a valid login.

## 2. What role does salt play during recomputation?

### 2.1. Salt is not a second secret password

A **salt** is random data generated individually for each password hash creation, typically using a CSPRNG. Salt ensures two records with the same password normally have different digests, blocking bulk reuse of precomputed hash tables and limiting shared guessing across accounts.

Salt **does not need to be secret**: an Argon2id or bcrypt password hash routinely contains the salt right inside the stored string. An attacker with a dump still sees the salt; additional protection comes from password KDF cost and password unpredictability.

During **verification**, the salt acts like a fixed input parameter locked in when the hash was created, not a value to regenerate randomly. Changing the salt causes the KDF to typically emit a different digest even when the password has not changed.

### 2.2. Logical representation of a record

A stored credential can be pictured with these components:

```text
stored_credential = {
    algorithm: "argon2id" | "bcrypt" | "scrypt" | "pbkdf2",
    version: algorithm_or_record_version,
    cost: algorithm_specific_parameters,
    salt: random_bytes_used_at_creation,
    digest: derived_result
}
```

This is a **logical model**, not a mandatory format across all libraries. Argon2id and bcrypt usually bundle critical fields into a single hash string. scrypt/PBKDF2 may use framework-defined formats or separate columns. When verifying, the application must reproduce the **exact** computation of that record.

Conceptually, if the hash created at registration is:

```text
digest_saved = KDF(
    password_original,
    salt_saved,
    algorithm_saved,
    cost_saved
)
```

then at login the system computes:

```text
digest_candidate = KDF(
    password_entered,
    salt_saved,
    algorithm_saved,
    cost_saved
)
```

and checks whether `digest_candidate` matches `digest_saved`. **The stored salt and parameters are reused for verification; the candidate password is essentially the only variable.**

In practice, use the library's verifier API rather than manually decoding, recomputing, and comparing bytes for Argon2id/bcrypt.

## 3. End-to-end verification workflow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant DB as Credential store
    participant K as Password hashing library

    U->>A: Submit identifier and candidate password
    A->>A: Input limits, anti-abuse, admission control
    A->>DB: Read account's password_hash and metadata
    DB-->>A: Stored hash (algorithm, cost, salt, digest)
    A->>A: Validate scheme, format, and allowed cost
    A->>K: verify(stored_hash, candidate_password)
    Note over K: Reuse stored hash's salt/cost
    K-->>A: Match / mismatch / technical error
    alt Match
        A->>A: Check status, MFA, and risk signals
        A-->>U: Issue session upon full authentication
    else Mismatch
        A-->>U: Generic login error
    else Hash/cost/resource error
        A->>A: Record safe telemetry
        A-->>U: Controlled failure or error response
    end
```

**Detailed steps:**

1. **Receive input over a secure connection:** plaintext password exists only transiently in the required processing flow; never put it in URLs, logs, analytics, or public queues.
2. **Early anti-abuse:** enforce request size limits, attempt rates per account/source, and KDF worker pool capacity.
3. **Read the record:** fetch the intact password hash and metadata bound to the **right account**; never pull a salt from another record or use a global system salt.
4. **Validate record validity:** ensure scheme, version, cost, and field lengths are within allowed bounds; never allocate unbounded resources from malformed metadata.
5. **Recompute:** the library uses the candidate password, **old salt**, **old cost**, and exact algorithm to verify.
6. **Handle outcome:** on match, proceed to additional authentication steps; on mismatch, return a generic error; technical errors are reported internally safely.
7. **Upgrade when appropriate:** if the old hash is outdated and the user has been validly verified, generate **a new hash with a fresh salt** per current policy.
8. **Issue session:** execute only after all authentication steps, account policies, and risk conditions are satisfied.

A successful login **does not mean** sending the password hash or salt back to the client. Credential data remains server-side and session creation must be independently protected.

## 4. Why "re-hash and compare strings" usually fails

A very common beginner bug:

```text
# WRONG PSEUDOCODE — DO NOT USE
candidate_hash = password_hasher.hash(password_entered)
return candidate_hash == stored_hash
```

Many password hashing libraries generate a fresh random salt on each `hash` call. For the same password, the new output **usually differs** from the old string because the salt differs. Even if `hash()` uses current cost, the old record might have used another cost.

Therefore, do this instead:

```text
# DESIGN-LEVEL CORRECT PSEUDOCODE
return password_hasher.verify(stored_hash, password_entered)
```

The library reads the exact parameters from the stored hash and performs the right comparison, rather than the app guessing how to assemble salt/digest.

### 4.1. Same password, different salts

Qualitative example, not real hashes:

| Creation | Password | Salt | Digest |
|---|---|---|---|
| Registration A | `correct-horse-example` | `salt_A` | `digest_A` |
| Registration B | `correct-horse-example` | `salt_B` | `digest_B` |
| Verify A | `correct-horse-example` | **`salt_A`** | Output matches `digest_A` |
| Broken Verify A | `correct-horse-example` | **new salt C** | Usually does not match `digest_A` |

**Do not generate a new salt** in the Verify A step. A fresh salt is appropriate only when creating a **new credential**, such as registration, password change, password reset, or hash upgrade.

### 4.2. Wrong salt, wrong cost, and wrong encoding

Not only salt: if a password was hashed with scrypt `N/r/p`, PBKDF2 `iterations`, or Argon2id `m/t/p`, changing parameters during recomputation alters the output. If the system changes encoding or Unicode policies, password input bytes can change even when the user sees the same string.

Hence, **store and read metadata accurately**, and keep password-handling rules consistent. Never silently `trim()`, alter case, or normalize Unicode during verification if those rules were not applied when creating the hash.

## 5. Verification APIs per algorithm

| Algorithm | Record typically contains | Proper recomputation method | Common mistakes |
|---|---|---|---|
| **Argon2id** | PHC string: variant/version, `m/t/p`, salt, digest | Use `argon2-cffi` `PasswordHasher.verify(stored, password)` or framework verifier | Calling `hash(password)` with a new salt then comparing strings; skipping valid legacy-cost hashes |
| **bcrypt** | `$2b$...` string or compatible variant: cost, salt, digest | Use `bcrypt.checkpw(password_bytes, stored_hash_bytes)` | Unchecked truncation >72 bytes; incompatible encoding/version |
| **scrypt** | Scheme/version, `N/r/p`, salt, and derived key; library-specific format | Use framework verifier; if self-managing schema, derive again with **exact N/r/p, salt** | Using new `N` to verify old hashes; reading unbounded costs from DB |
| **PBKDF2** | PRF/HMAC, iterations, salt, digest, and version | Use existing verifier; if illustrating manual compute, `pbkdf2_hmac` with old params + safe digest compare | Forgetting to store iterations/PRF, generating new salt, or improper comparison |

No universal mechanism converts between two algorithms by comparing two hash strings. `bcrypt(password)` and `Argon2id(password)` are outputs of two different schemes; migration requires **verifying under the old scheme first**.

### 5.1. Argon2id string template

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

This is a PHC syntax example, **not a valid hash string** because it contains placeholders. In many libraries, `m` is given in KiB, `t` is time/passes, and `p` is parallelism. The numbers above **only illustrate formatting**, not fixed production thresholds.

During verification, the application must let the library process the embedded salt/cost in the string. Configuring a new `PasswordHasher` instance with current cost **does not mean the verifier applies the new cost to check old hashes**; the new cost is normally used when creating new hashes.

## 6. Python example: Argon2id verify reusing the stored hash's salt

The illustrative package is `argon2-cffi`. The code uses the high-level API to avoid manual PHC parsing or digest comparison. In a real system, code also needs a DB, secret handling, anti-abuse, MFA, concurrent KDF limits, and session management.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Parameters only illustrate the API; benchmark before production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    # Fresh salt generated by library, embedded in PHC string.
    return hasher.hash(password)

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        # Automatically reads salt, variant, and cost from stored_hash.
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Production: data/algorithm errors need separate safe telemetry.
        return False

stored = create_password_hash("sample-passphrase-not-for-real-use")
assert verify_password("sample-passphrase-not-for-real-use", stored)
assert not verify_password("wrong-string", stored)

# Two new creations generate fresh salts, so strings usually differ.
second = create_password_hash("sample-passphrase-not-for-real-use")
assert second != stored
assert verify_password("sample-passphrase-not-for-real-use", second)
```

In this code, `hasher.verify(stored_hash, password)` demonstrates the exact meaning of **recompute with salt**: the app neither generates a new salt nor reconstructs the PHC string manually. The sample distinguishes wrong passwords from format errors for operational separation, returning `False` to callers so no session is granted on invalid hashes.

**Limitation:** two hashes of the same password normally differ thanks to new salts, yet checking `stored != second` is not a test of RNG quality. Salts must come from a trusted library's CSPRNG and be managed per policy.

### 6.1. Rehash after verify is not verify

Libraries can also provide a function checking whether a hash needs upgrading under current configuration:

```python
def maybe_rehash_after_success(password: str, stored_hash: str) -> str | None:
    # Call only after verify(stored_hash, password) succeeded.
    if hasher.check_needs_rehash(stored_hash):
        return hasher.hash(password)  # NEW salt, current cost.
    return None
```

This function **only returns a new hash**, without writing to the DB. In real usage, perform a conditional update against the old version/hash so it does not overwrite a concurrent password change, and account for the extra RAM/CPU cost of rehashing.

## 7. Python example: controlled manual recomputation with PBKDF2

To make inputs explicit, we illustrate PBKDF2-HMAC-SHA-256 since its direct API accepts `salt` and iteration count. This is an **educational sample** of password KDF structure, not encouragement to build custom password hashing when frameworks provide vetted verifiers.

**Principle:** at hash creation, salt is randomly generated; at verification, the program **decodes the stored salt**, reads the exact iterations, and recomputes the digest from the candidate password.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

# Illustrative parameters, not production cost recommendations.
ITERATIONS = 250_000
SALT_LEN = 16
DK_LEN = 32
MAX_PASSWORD_BYTES = 2048

def as_password_bytes(password: str) -> bytes:
    value = password.encode("utf-8")
    if len(value) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds application byte limit")
    return value

def encode64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")

def decode64(text: str, length: int) -> bytes:
    if not isinstance(text, str) or len(text) > 128:
        raise ValueError("Malformed hash data")
    raw = base64.b64decode(text, validate=True)
    if len(raw) != length:
        raise ValueError("Invalid length")
    return raw

def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)   # Generate NEW salt.
    digest = hashlib.pbkdf2_hmac(
        "sha256", as_password_bytes(password), salt,
        ITERATIONS, dklen=DK_LEN,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "version": 1,
        "iterations": ITERATIONS,
        "salt": encode64(salt),
        "digest": encode64(digest),
    }

def verify_record(candidate: str, record: dict) -> bool:
    try:
        if not isinstance(record, dict):
            return False
        if record.get("scheme") != "pbkdf2-hmac-sha256":
            return False
        if type(record.get("version")) is not int or record["version"] != 1:
            return False

        # Allowed profile checked BEFORE running KDF.
        # Systems with multiple profiles must use an approved legacy allowlist.
        if type(record.get("iterations")) is not int:
            return False
        if record["iterations"] != ITERATIONS:
            return False

        salt_saved = decode64(record["salt"], SALT_LEN)
        digest_saved = decode64(record["digest"], DK_LEN)

        # Core point: reuse record's salt_saved and ITERATIONS.
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256", as_password_bytes(candidate), salt_saved,
            record["iterations"], dklen=DK_LEN,
        )
        return hmac.compare_digest(candidate_digest, digest_saved)
    except (ValueError, TypeError, KeyError, binascii.Error):
        return False

stored = create_record("dummy-password-not-for-real-use")
assert verify_record("dummy-password-not-for-real-use", stored)
assert not verify_record("other-password", stored)
```

### 7.1. Why does the code store iterations?

Suppose the system created old hashes with `iterations=250000`, then raised policy to a higher count the next year. **Verifying old hashes must use 250000**, not the new default to compute the candidate digest. Only after verification succeeds can a new hash be created with current configuration and a **fresh salt**.

The example intentionally supports only **one allowed profile** to avoid running unchecked costs. In real deployments, maintain a registry of approved profiles (algorithm/PRF, iterations, length, version) with resource caps. Never accept arbitrary iteration counts merely because they appear in a record.

### 7.2. Why use `compare_digest`?

`hmac.compare_digest` is designed to reduce digest-comparison leaks caused by exiting early at the first differing byte. However:

- It addresses only the **digest comparison step**, not making the entire login constant-time.
- If inputs have wrong types or different lengths, behavior may differ; the example checks exact `DK_LEN` beforehand.
- DB reads, hash parsing, KDF calculation, account checks, and error paths can still introduce timing differences.
- Pair it with generic error messages and **user enumeration** mitigations rather than relying on `compare_digest` alone.

For Argon2id or bcrypt, **prefer the library verify API**; there is no need to call `compare_digest` manually afterward, as the library manages digest comparison and formatting.

## 8. Common misconceptions about salt during verification

| Misconception | Consequence | Correct practice |
|---|---|---|
| Generate a new salt on every login | New digest normally differs, rejecting valid users | Use the salt inside the stored hash |
| Share one global salt across all accounts for easy verification | Weakens isolation of guesses across accounts | Generate a unique salt on each **new hash creation** |
| Salt must stay secret to be secure | Confuses salt with pepper | Salt can live alongside the hash; pepper (if used) must be managed secretly separately |
| Use username as salt instead of CSPRNG | Salt is predictable, can collide, or complicates migration | Let the library generate a proper random salt |
| Concatenate salt and password then run SHA-256 | Offline guesses remain very cheap | Use a dedicated password KDF |
| Use current cost to recompute all old hashes | Legacy hashes may fail verification | Read stored cost/algorithm and use an appropriate verifier |
| Hash old digest with a new algorithm and compare to password | Not equivalent to deriving from the password | Verify via old scheme, rehash from valid password |
| Compare whole hash strings after a fresh `hash()` | Fresh random salt changes the string | Use `verify` or recompute with old salt/cost |
| Change salt while keeping the old digest on upgrade | Hash will no longer verify properly | Rehash completely from password with a fresh salt |
| Skip validating hash metadata | Excessive costs or bad formats can cause DoS | Parse and allowlist profiles before KDF |

### Pepper differs from salt during verification

If a system uses a **pepper** (a server-side secret kept outside the DB), the verification step must apply the **exact pepper mechanism** prescribed by the scheme. Peppers are never generated randomly per login, and cannot be arbitrarily added or removed while still verifying old records.

Changing a pepper requires key management planning, versioning, and dedicated migration/reset; do not concatenate password, pepper, and salt ad hoc and call it a standard scheme. Pepper does not replace salt or proper work factors.

## 9. Validating format, cost, and byte encoding before recomputation

### 9.1. Why not trust every parameter in a stored hash?

Self-describing formats store cost alongside the hash to support verifying old records. Yet if a record is corrupted or tampered with, huge `memory_cost` or `iterations` parameters can force the server to consume unexpected RAM/CPU.

Therefore:

1. Confirm the algorithm/version is within the supported set.
2. Verify structure, lengths, and decoding method for salt/digest.
3. Validate cost against a **policy allowlist**, accounting for valid legacy profiles.
4. Bound password/request sizes before KDF, refusing unbounded strings.
5. Enforce concurrency limits on KDF operations and timeouts/backpressure.
6. Fail safely on malformed data without guessing alternative algorithms.
7. Never turn technical errors into "verification succeeded."

**Do not lock out all legacy users** by permitting only the latest parameters. Maintain vetted legacy profiles and a rehash plan; if a record can no longer be verified safely, use a protected password reset flow.

### 9.2. UTF-8, Unicode, and long passwords

Passwords become byte inputs to KDFs after encoding. Visually identical strings can have different Unicode representations; character count does not necessarily equal UTF-8 byte length.

- Do not silently `trim`, lowercase, or Unicode-normalize at login if hash creation did not do so.
- If a product has a documented normalization policy, apply the exact same rules at creation and verification, and version changes.
- With **bcrypt**, many implementations process at most **72 bytes**, or error when exceeded depending on the library. Silent truncation in legacy hashes demands cautious migration; matching a prefix does not prove the suffix was ever checked.
- With Argon2id/scrypt/PBKDF2, still enforce **reasonable** input bounds to prevent resource abuse, even without bcrypt's 72-byte rule.

## 10. Defending the login flow when KDFs are expensive

Strong password KDFs raise costs for an attacker holding a hash dump, yet every online attempt forces the **server** to perform the same work. This creates a Denial-of-Service vector if operations are left unbounded.

```mermaid
flowchart TD
    A["Receive login request"]
    B["Size limits and anti-abuse"]
    C{"Eligible?"}
    D["Challenge / controlled rejection"]
    E["Acquire bounded KDF slot"]
    F{"Budget available?"}
    G["Backpressure or overload response"]
    H["Read + validate stored hash"]
    I["Verify with old salt and cost"]
    J["MFA / risk check / status"]
    K["Issue session or generic error"]
    A --> B --> C
    C -- "No" --> D
    C -- "Yes" --> E --> F
    F -- "No" --> G
    F -- "Yes" --> H --> I --> J --> K
```

Key defensive layers:

- **Multi-dimensional rate limiting:** by account, source, device/risk signals, and global traffic. Never rely solely on IP.
- **KDF worker pool/semaphore:** bound concurrency to actual process/pod CPU and RAM, including rehash and dummy hash work.
- **Bounded queues and backpressure:** never let requests queue endlessly or allow retries to amplify load.
- **Proper cancellation handling:** release permits only when native KDF execution **actually finishes**, not merely when the HTTP request cancels.
- **MFA/passkeys:** prevent complete reliance on a password that might already be compromised.
- **Safe telemetry:** measure KDF counts, latency, CPU, RAM, timeouts, format errors, and upgrade rates; never log passwords or full hashes.

### 10.1. User enumeration and dummy hashes

If a system responds fast when an account is missing yet runs a KDF when it exists, timing differences can reveal account presence. A precomputed **dummy hash** with appropriate cost can be considered to execute a verification path on non-existent accounts. However, dummy KDFs also consume CPU/RAM and must stay within budget.

Fully uniform response times cannot be guaranteed via a dummy hash alone: DB lookups, legacy hash formats, MFA, account lockouts, and system load all contribute. Test for leaks across the entire API, use generic error messages, and apply rate limiting.

### 10.2. Mismatches and technical errors must be distinguished internally

- **Mismatch:** candidate password does not match a valid record's digest.
- **Invalid hash:** record missing fields, corrupted encoding, wrong scheme/version, or outside supported profiles.
- **Resource error:** out of RAM, slots exhausted, timeout, or disallowed cost limit.
- **Account policy failure:** account locked, MFA incomplete, or ineligible status.

Public clients can receive non-disclosing responses, yet **internal telemetry must classify accurately** so operators detect data issues or DoS. Never mask out-of-memory failures as wrong-password counts and miss operational incidents.

## 11. Upgrading hashes: when to use the old salt, when to generate a new salt?

Standard upgrade workflow:

```text
login_attempt(password):
    stored = credential_store.load(account)

    # Step A: VERIFY OLD hash.
    verified = verify_with_stored_algorithm_cost_salt(password, stored)
    if not verified:
        return login_failure

    # Complete appropriate authentication policies and risk checks.
    enforce_account_policy_and_required_factors()

    if hash_policy.needs_upgrade(stored):
        # Step B: NEW HASH, using FRESH salt from CSPRNG.
        upgraded = current_password_hasher.hash(password)
        credential_store.compare_and_swap(stored, upgraded)

    return authenticated_session
```

**Step A** must use the old salt/cost to verify whether the entered password matches the current credential. **Step B** generates a fresh salt to build a new record with the target algorithm/cost.

Never generate a fresh salt and mix it with the old digest. Nor can `old_digest` be directly transformed into an Argon2id hash of the original password without the input password. If an account is dormant too long or the old scheme is too weak to keep verifying, require a secure reset flow.

### Rehashing can demand extra resources

An upgrade request may run **verification with the old KDF and hashing with the new KDF**. If the new cost uses more RAM, budget concurrency accordingly, especially during rollouts touching many legacy hash accounts. Conditionally update the DB to avoid overwriting a password change from another session.

**Rollback note:** new hashes created after a canary deployment still must be verifiable if the application rolls back. Reverting hash-creation settings does not revert already-upgraded database rows back to the prior scheme.

### Already-leaked data is not retroactively protected

If an old hash dump was already stolen, raising cost and rehashing today **does not make the old dump harder to guess**. On an incident, investigate, require password changes where appropriate, revoke suspicious sessions, strengthen MFA, and protect the credential store.

## 12. Practical scenario: 3 accounts and two algorithms

A learning platform is migrating from PBKDF2 to Argon2id. Developers find the following records (**hypothetical** data):

| Account | Stored scheme | Salt | Cost |
|---|---|---|---|
| A | PBKDF2-HMAC-SHA-256 | `salt_A` | 200,000 iterations |
| B | PBKDF2-HMAC-SHA-256 | `salt_B` | 200,000 iterations |
| C | Argon2id | `salt_C` | m/t/p per PHC |

Users A and B happen to choose the **same password**. A junior developer suggests:

> "Since we switched policy to Argon2id, on every login let's compute Argon2id(password) and compare it to the DB hash; if different, treat it as wrong."

**Why is this wrong?** Hashes A and B belong to PBKDF2, whereas the new algorithm is Argon2id. They cannot be compared as the same digest type. Even when both are PBKDF2, salt A differs from salt B and each account's **own salt** must be used; likewise, the old hash's cost must be preserved during verification.

**Correct workflow:**

1. When A logs in, identify the stored PBKDF2 scheme and confirm iterations fall within the allowed legacy profile.
2. Recompute using `password_A_entered`, **salt A**, and **200,000 iterations**; compare to digest A via an appropriate mechanism.
3. After verifying and completing authentication policies, create a **new Argon2id hash with a fresh salt** for A.
4. When B logs in, verify independently using **salt B** even though B shares a password with A.
5. When C logs in, use the **Argon2id verifier** per the m/t/p inside hash C.
6. If any hash is malformed or requests abnormal costs, do not execute the KDF with arbitrary parameters; log the error and use a safe recovery flow.

**Checkpoint:** B cannot use salt A to verify B's password. Even with the same password, two properly created records must have distinct salts and differing corresponding digests.

## 13. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `hash(password)` and comparing against stored string | New salt alters string | Use `verify(stored_hash, password)` |
| Generating a fresh salt during verification | Fails to reproduce the original computation | Reuse the stored credential's salt |
| Using one shared salt "for simplicity" | Loses cross-record guessing isolation | Generate a unique salt for every new hash |
| Ignoring cost/variant stored in record | Legacy records mismatch or fail handling | Parse metadata properly via supported libraries |
| Trying a weaker verifier when current verifier fails | Can create downgrade paths and algorithm confusion | Select scheme from trusted metadata |
| Early-exit byte comparison | Can leak via timing | Use appropriate verify/digest comparison APIs |
| Changing Unicode encoding/trimming at login | Valid users rejected or distinct strings treated alike | Maintain versioned input conventions |
| Taking cost from the request | Can cause abnormal CPU/RAM exhaustion | Allowlist profiles and enforce admission control |
| Treating KDF/OOM errors as wrong password and ignoring | Hides outages and abuse behavior | Classify in telemetry, respond safely |
| Rehashing with old salt and new cost without version control | Causes confusion/fresh-salt policy violations | Create a new credential with a fresh salt via library |
| Assuming password KDF replaces MFA | Compromised passwords still log in | MFA/passkeys, rate limiting, session management |
| Only raising cost after a breach without addressing accounts | Stolen dump and exposed passwords remain at risk | Assess incident, change passwords, revoke sessions if needed |

## 14. Checklist and self-check questions

**Implementation checklist:**

- [ ] Credential store saves algorithm/version/cost/salt/digest needed for verification.
- [ ] Every **new** hash creation uses a unique random salt from a CSPRNG.
- [ ] Every **verification** uses the exact salt and cost in the stored hash; never generates a fresh salt.
- [ ] Library verify/checkpw APIs are used for Argon2id/bcrypt and framework verifiers for other schemes where available.
- [ ] With self-managed scrypt/PBKDF2 schemas, re-derivation runs only after validating scheme, profile, salt, and digest.
- [ ] Password encoding and Unicode handling are consistent; legacy bcrypt input limits are controlled.
- [ ] Digests are compared safely, avoiding custom early-exit comparisons.
- [ ] Non-existent account paths are designed to reduce enumeration, with anti-abuse and dummy hashes where appropriate.
- [ ] Concurrent KDF caps, memory/CPU budgets, bounded queues, and proper timeout/cancellation handling exist.
- [ ] Technical errors and mismatches are classified internally; clients never learn credential details.
- [ ] Rehashing runs after verification from a valid password with a **fresh salt**, conditional updates, and a rollback plan.
- [ ] Full sessions follow account policy, MFA/passkeys, and risk checks.
- [ ] Plaintext passwords, full password hashes, reset tokens, and session tokens are never logged.

**Self-check questions:**

1. Why can `hasher.hash(password)` called again at login usually not be compared directly to the stored hash string?
2. When should a fresh random salt be generated, and when should the old salt be reused?
3. If A and B use the same password with different salts, which salt does B's verification step need?
4. Why does PBKDF2 need to store iteration counts and PRF alongside salt/digest?
5. What does `hmac.compare_digest` help with, and why is it insufficient to make the entire login constant-time?
6. Why must arbitrary `N` or `memory_cost` values never be taken from a login request?
7. How should a system handle a stored hash that is corrupted or uses an unsupported legacy KDF profile?
8. If policy changes from bcrypt to Argon2id, why must verification still run bcrypt for permitted legacy records?
9. Why can bcrypt's 72-byte input limit cause issues during hash migration?
10. Why must MFA and account status be checked after successful verification before issuing a session?
11. How does rehashing at login affect CPU/RAM and concurrent DB updates?
12. Why does upgrading hashes today not retroactively protect an already-stolen hash dump?

**Takeaway:** `recompute with salt` means **re-executing the exact password KDF operation that created the credential**: same algorithm, same parameters, same stored salt, but with the candidate password. If the result matches, the system has grounds to validate the password step; account and session protections must still run. When creating a **new hash**, generate a fresh salt and record full metadata—never confuse verification with rehashing.
