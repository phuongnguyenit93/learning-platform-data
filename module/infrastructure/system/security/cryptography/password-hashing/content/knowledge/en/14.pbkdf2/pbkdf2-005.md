# PBKDF2-HMAC-SHA256: Principles, Cost, and Safe Password Storage

## 1. What Problem Does PBKDF2-HMAC-SHA256 Solve?

A service must verify user passwords, yet **should never store plaintext passwords** or store them in a decryptable encrypted form. If only `SHA256(password)` or `SHA256(salt || password)` is used, an attacker who obtains a copy of the database can test vast numbers of candidates offline because SHA-256 is designed for fast data processing.

**PBKDF2** (*Password-Based Key Derivation Function 2*) is a password-based key derivation function specified in **RFC 8018**. When **HMAC-SHA256** is chosen as the pseudorandom function (*PRF*), PBKDF2 runs many HMAC rounds to turn a password and salt into a derived output. The iteration count acts as a **work factor**: it can be tuned so each password guess costs more CPU.

In module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, PBKDF2-HMAC-SHA256 is one of four options to understand alongside **Argon2id, bcrypt, and scrypt**. The learning goal is knowing how to use salts, choose and upgrade iteration counts, verify hashes properly, protect logins, and recognize PBKDF2's limits against **offline password guessing**.

After this lesson, learners can:

1. Distinguish **PBKDF2**, **HMAC**, and **SHA-256**, rather than lumping them into a plain hash operation.
2. Explain the meaning of `password`, `salt`, `iterations`, and `dkLen`.
3. Create, store, and verify a password hash using Python's `hashlib.pbkdf2_hmac`.
4. Design metadata sufficient to verify old hashes and **rehash after successful login**.
5. Recognize why PBKDF2 increases CPU cost yet **lacks memory hardness** like Argon2id and scrypt.

**Key point:** PBKDF2-HMAC-SHA256 is a standardized option with tunable compute cost and wide support. It fits environments with compatibility requirements; however, when modern memory-hard password hashing can be used, **Argon2id is typically the preferred choice for new systems**.

## 2. Distinguishing SHA-256, HMAC-SHA256, and PBKDF2-HMAC-SHA256

These three terms are related, yet serve different roles:

| Component | Nature | Suitable standalone for password storage? |
| --- | --- | --- |
| **SHA-256** | Cryptographic hash producing a 256-bit output; fast to compute | **No**; too fast to resist offline password guessing |
| **HMAC-SHA256** | Message authentication code using a key and SHA-256; output depends on key and message | **Should not be used standalone** for password hashing; lacks a built-in multi-round cost mechanism |
| **PBKDF2-HMAC-SHA256** | KDF repeating HMAC-SHA256 for a configured number of rounds; combines password, salt, iterations, and output length | **Can be used** to store/verify passwords when configured properly with a unique salt and sufficient iterations |

HMAC is not simply `SHA256(key || message)`. It is a standardized keyed message authentication construction using two nested key-processing and hash passes. In PBKDF2, **the password acts as the secret input key to the PRF**, while the salt and iteration state act as the message fed into the PRF.

PBKDF2 does not "encrypt" passwords. The derived output is used for **verification comparison** or to produce key material in properly designed contexts. There is no PBKDF2 decryption operation to return the original password when a user forgets it.

### 2.1. Conceptual Diagram

```mermaid
flowchart TD
    A["Submitted password"] --> D["PBKDF2-HMAC-SHA256"]
    B["Unique CSPRNG salt per hash"] --> D
    C["Iteration count and output length"] --> D
    D --> E["Derived key / password verifier"]
    E --> F[("Database: algorithm, salt, iterations, dkLen, verifier")]
    G["Candidate password on login"] --> H["Recompute PBKDF2 from stored metadata"]
    F --> H
    H --> I{"Safe match?"}
    I -->|Yes| J["Proceed to MFA and issue session"]
    I -->|No| K["Reject and apply rate limiting"]
```

Applications must never assume that deriving passwords with HMAC-SHA256 removes the need to care about password selection, credential stuffing, phishing, or session management.

## 3. PBKDF2 Formula and Meaning of Each Parameter

At the model level, write:

```text
DK = PBKDF2(PRF=HMAC-SHA256, P, S, c, dkLen)

P     = password, encoded to bytes under a consistent rule
S     = random salt unique to this hash creation
c     = iteration count, HMAC rounds per output block
dkLen = number of output bytes to derive
DK    = derived key
```

Per PBKDF2's structure in RFC 8018, the `i`-th output block is computed as:

```text
U1 = PRF(P, S || INT_32_BE(i))
U2 = PRF(P, U1)
U3 = PRF(P, U2)
...
Uc = PRF(P, U(c-1))

T_i = U1 XOR U2 XOR ... XOR Uc

DK = T_1 || T_2 || ... || T_l, truncated to dkLen bytes
```

`INT_32_BE(i)` is the block index `i` encoded as four big-endian bytes. With HMAC-SHA256, each `Uj` is **32 bytes**, since SHA-256 produces a 256-bit output.

If `dkLen=32` bytes, PBKDF2 needs **only one output block**. If more than 32 bytes are requested, the algorithm computes additional blocks accordingly. Increasing `dkLen` does not substitute for selecting an appropriate `c`: a longer output does not make a weak password harder to guess.

### 3.1. Operational Parameters

| Parameter | Security role | Implementation rule |
| --- | --- | --- |
| **`P` — password** | Secret input known by the user | Never log or send to analytics; encode bytes/Unicode consistently at creation and verification |
| **`S` — salt** | Differentiates records, curbs matching duplicate passwords and precomputed tables | Generate with a CSPRNG for **each** hash creation; e.g., 16 random bytes or more |
| **`c` — iterations** | Raises CPU cost of **each guess** | Choose based on current guidance and benchmarks; store with hash to verify legacy hashes |
| **`dkLen`** | Sets derived verifier length | 32 bytes can be used with HMAC-SHA256; store/standardize format clearly |
| **PRF name** | Identifies the HMAC and underlying hash | Explicitly store `PBKDF2-HMAC-SHA256`; never ambiguously interpret as PBKDF2-SHA1 |

**A salt is not a pepper.** Salts are normally stored publicly alongside password hashes; a pepper (if used) is a separate secret key outside the database requiring lifecycle and recovery management. Salts do not slow down an HMAC round by design; **iterations are what make each guess take more work**.

### 3.2. Why Is HMAC-SHA256 a Clear Choice?

PBKDF2 supports various PRFs. If a system stores hashes based on PBKDF2-HMAC-SHA1 and switches to HMAC-SHA256, **that is an algorithm change**, not just an iteration bump; verification must recognize historical PRFs before rehashing. While SHA-1 has collision weaknesses in other applications, evaluating a password system still requires checking **iterations, inputs, password policy, and offline guessing exposure**. For new systems choosing PBKDF2, HMAC-SHA256 is a common, clearer option.

## 4. How Do Iterations Slow Down Guessing?

When an attacker obtains only the database containing salts and verifiers, they can test candidate passwords using the same PBKDF2 function and stored iteration count. Increasing the iteration count from `c` to `2c` roughly **doubles** the core HMAC work per output block.

Qualitative example:

```text
c = 100,000  -> baseline HMAC cost
c = 200,000  -> roughly 2x the work of 100,000
c = 600,000  -> roughly 6x the work of 100,000
```

These iteration counts are **not speeds or universal production baseline configurations**. Across different libraries, CPUs, caches, and loads, actual latency varies. Select iteration counts using maintained security guidance and benchmarks on real infrastructure; **600,000 iterations with HMAC-SHA256** can serve as an *illustrative value*, not a promise of "absolute security" or a substitute for checking current guidelines.

### 4.1. Illustrating Impact on Guessing Time

Suppose an attacker needs to check **2 million candidates** against one hash:

- If a hypothetical device tests **10,000 candidates/second**, it needs about **200 seconds**.
- If tuning reduces that speed to **100 candidates/second**, it needs about **20,000 seconds**, or nearly **5.6 hours**.

**These numbers are completely hypothetical**, not actual PBKDF2 benchmark speeds. Attackers can use GPUs/ASICs, multiple machines, and prioritize common passwords first; if a weak password appears within the first 10 candidates, high iterations will not make it strong.

### 4.2. Major Limitation: PBKDF2 Is Not Memory-Hard

PBKDF2 creates a chain of dependent HMAC computations per **output block**, yet its working memory footprint is relatively small. An attacker with parallel hardware can compute **many independent candidates** simultaneously; raising iterations alone does not impose large per-candidate RAM requirements like memory-hard algorithms do.

This is the core difference:

| Algorithm | Tunable CPU cost | Large tunable memory cost |
| --- | --- | --- |
| **PBKDF2-HMAC-SHA256** | Yes, via `iterations` | **No**, lacks memory-hard mechanisms like Argon2id/scrypt |
| **bcrypt** | Yes, via `cost` | Not memory-hard like Argon2id/scrypt |
| **scrypt** | Yes, via `N`, `r`, `p` | Yes, memory-hard algorithm |
| **Argon2id** | Yes, via `t` and parameter interactions | Yes, via `m` with a memory-hard structure |

If an organization must use PBKDF2 for compatibility or approved cryptographic module policies, it must still assess offline cracking risk and configure sufficiently high iterations. **Using a standardized algorithm does not automatically make a deployment FIPS-compliant**: compliance also depends on usage, version, and validation of the actual cryptographic module.

## 5. Designing Verifier and Metadata Storage

A password hash is more than derived bytes alone. To verify accurately years later and raise cost when needed, store the **algorithm, PRF, iterations, salt, and output length**.

Example application-specific format:

```text
pbkdf2_sha256$600000$<salt-base64>$<verifier-base64>
```

This is a **syntax illustration**, not a valid hash. It assumes a 32-byte verifier; real records contain valid Base64-encoded salts and verifiers. Another system might use a standardized string format or separate columns:

| Field | Illustrative value | Function |
| --- | --- | --- |
| `algorithm` | `pbkdf2_hmac_sha256` | Exact algorithm identifier |
| `iterations` | `600000` | Round count at hash creation time |
| `salt` | 16 random bytes, Base64-encoded | Unique salt per hash |
| `hash` | 32 result bytes, Base64-encoded | Verification value |
| `format_version` | `1` | Allows future encoding or format changes |

### Choosing a Format and Handling Input Data

- **Never store plaintext passwords** or keep a "decryptable copy" to email when forgotten.
- Do not log passwords, unusual salt constructs, or real verifiers in access logs; salts are not secret, yet password hash records should still have restricted read access.
- Password inputs must be processed **consistently**: e.g., UTF-8 encoding and normalization rules (if any) must not change unexpectedly when verifying older accounts.
- **Never arbitrarily `trim()`, lowercase, or truncate passwords** before hashing. Two strings a user considers distinct should not silently collapse into the same password.
- Enforce **reasonable, documented input length limits** to prevent resource abuse while supporting long passphrases and password managers. Ideally define both display character limits and byte limits per implementation.
- When reading parameters from the database, enforce **allowed formats and historical configurations**, capping iterations and output length. Never let external requests supply massive iteration counts to cause DoS.

When two accounts share a password, unique random salts cause the two PBKDF2 verifiers to **normally differ**. Therefore, comparing raw hash strings between two accounts cannot determine whether they share the same password.

## 6. Python Practice: Creating, Verifying, and Upgrading PBKDF2-HMAC-SHA256

Python provides `hashlib.pbkdf2_hmac()`, enabling PBKDF2 implementation via a built-in cryptographic library rather than hand-coding HMAC loops. The code below is an **educational example with basic input validation**; it does not replace a full authentication service.

### 6.1. Creating a Password Hash With a Random Salt

```python
import base64
import hashlib
import hmac
import secrets

ALGORITHM_TAG = "pbkdf2_sha256"
CURRENT_ITERATIONS = 600_000  # Example; review guidelines and benchmark
SALT_BYTES = 16
DK_BYTES = 32


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def _derive(password: str, salt: bytes, iterations: int) -> bytes:
    # Do not strip/lower/truncate the password.
    # If the product uses Unicode normalization, apply it consistently
    # and plan how historical account passwords are handled.
    password_bytes = password.encode("utf-8")
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        iterations,
        dklen=DK_BYTES,
    )


def create_password_hash(password: str) -> str:
    # The backend must enforce password policy before this step:
    # length, blocklist, input bounds, and reuse risk.
    salt = secrets.token_bytes(SALT_BYTES)
    derived = _derive(password, salt, CURRENT_ITERATIONS)
    return "$".join(
        (ALGORITHM_TAG, str(CURRENT_ITERATIONS), _b64(salt), _b64(derived))
    )
```

`CURRENT_ITERATIONS` only illustrates **how configuration is stored**, not a value guaranteed suitable for every product or reflecting the latest recommendation at all times. Before deploying, measure runtime on real infrastructure, analyze concurrent load, and check maintained PBKDF2 guidance.

### 6.2. Verifying and Proposing a Hash Upgrade

```python
# These bounds illustrate metadata validation controls.
# In production, inventory actual legacy configurations to accept
# the exact versions previously issued.
MIN_SUPPORTED_ITERATIONS = 10_000
MAX_SUPPORTED_ITERATIONS = 2_000_000
MAX_PASSWORD_BYTES = 4096


def verify_and_maybe_upgrade(
    password: str, stored: str
) -> tuple[bool, str | None]:
    try:
        if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
            return False, None

        tag, iterations_text, salt_text, hash_text = stored.split("$")
        if tag != ALGORITHM_TAG or not iterations_text.isascii():
            return False, None
        if not iterations_text.isdecimal():
            return False, None

        iterations = int(iterations_text)
        if not (MIN_SUPPORTED_ITERATIONS <= iterations <= MAX_SUPPORTED_ITERATIONS):
            return False, None

        salt = _unb64(salt_text)
        expected = _unb64(hash_text)
        if not (16 <= len(salt) <= 64 and len(expected) == DK_BYTES):
            return False, None

        actual = _derive(password, salt, iterations)
        if not hmac.compare_digest(actual, expected):
            return False, None

        # Only rehash a password that just verified successfully.
        if iterations < CURRENT_ITERATIONS:
            return True, create_password_hash(password)
        return True, None

    except (ValueError, UnicodeError, TypeError):
        # Malformed record structure or invalid password.
        return False, None
```

When the function returns `(True, new_hash)` with `new_hash` not `None`, the backend must save the new hash **using a conditional update** (verifying the stored hash is still the one just checked) or an appropriate transaction to avoid overwriting a concurrent password change.

Quick example:

```python
stored_a = create_password_hash("MatKhauDemo-Rieng-Cho-ViDu!")
stored_b = create_password_hash("MatKhauDemo-Rieng-Cho-ViDu!")

assert stored_a != stored_b  # Salt is generated randomly each time
assert verify_and_maybe_upgrade("MatKhauDemo-Rieng-Cho-ViDu!", stored_a)[0]
assert not verify_and_maybe_upgrade("chuoi-sai", stored_a)[0]
```

**Important sample limitations:** the example handles only one PBKDF2-HMAC-SHA256 format and illustrative metadata bounds. If a system holds legacy hashes with another algorithm, lower iterations, shorter salts, or different Unicode normalization, it needs a dedicated controlled compatibility verifier. Never change legacy checking rules without a plan, or you risk locking out users. The sample also omits DB persistence, MFA, sessions, login throttling, reset tokens, and breached-password checks.

### 6.3. Why Use `compare_digest`?

When comparing derived outputs, `hmac.compare_digest(actual, expected)` avoids certain timing variations caused by partial byte-by-byte comparisons. However, **do not treat this as complete timing-attack protection**: API processing time can still vary when an account exists vs. does not exist, when metadata is malformed, or when hashes have different iteration counts. Design generic login responses, limit info leaks, and measure the flow end-to-end.

## 7. Choosing Iterations via Benchmarks and Load Control

Because `iterations` directly affects CPU cost, it must be chosen alongside the **authentication server's** resource budget.

### 7.1. Measuring on a Production-Like Environment

1. **Consult maintained guidance** (such as OWASP and internal security policies) to determine a suitable floor before benchmarking.
2. Time `hashlib.pbkdf2_hmac("sha256", ...)` across several iteration counts on the actual deployment CPU and runtime.
3. Measure **concurrent verifications**: p50/p95/p99 latency, CPU, RAM, queue depth, verifications/second, and timeouts.
4. Simulate bots sending many bad logins; enforce rate limits, concurrent KDF caps, and resource-exhaustion safeguards.
5. Lock in a stable operating config, monitor legacy hashes, and plan a roadmap to raise iterations or switch algorithms as hardware, risk, or recommendations evolve.

No `100 ms` or `1 second` target is universally right. Raising iterations slows offline guessing, yet also costs server CPU on **every** login request.

### 7.2. Measuring Iterations in Python

```python
from statistics import median
from time import perf_counter

import hashlib
import secrets


def measure_iterations(count: int, repetitions: int = 5) -> float:
    salt = secrets.token_bytes(16)
    password = b"benchmark-only-not-a-real-password"
    elapsed_ms = []

    for _ in range(repetitions):
        start = perf_counter()
        hashlib.pbkdf2_hmac(
            "sha256", password, salt, count, dklen=32
        )
        elapsed_ms.append((perf_counter() - start) * 1000)

    return median(elapsed_ms)


for count in (200_000, 400_000, 600_000):
    print(count, measure_iterations(count), "ms (median)")
```

This snippet **does not yield universal numbers** for every machine, does not measure attacker capacity directly, and does not show concurrent load. Add concurrent load tests, especially when multiple KDF tasks share a node.

### 7.3. Defending Against DoS and Parameter Abuse

The verification path must never accept arbitrary `iterations`, `dkLen`, algorithm names, or hash formats from clients. Read metadata only from server-managed account data, verify against an allowlist of **previously issued** algorithms and configurations, and apply deliberate upper bounds.

Increasing iterations **does not replace** login attempt limits. If a bot sends thousands of requests, each triggering many HMAC rounds, the system can exhaust CPU. Combine multi-signal rate limiting, bounded queues, concurrency quotas, and monitoring. Never solve overload by silently **lowering iterations** during password verification.

## 8. Hash Upgrades and Algorithm Migration

A service may need to raise `iterations` as compute power grows or new guidance raises minimum thresholds. Old hashes do not automatically transition to the new configuration just because an environment variable changed.

### 8.1. Rehashing on Successful Login

```mermaid
flowchart TD
    A["User enters password"] --> B["Identify old hash algorithm/iterations"]
    B --> C["Verify with historical salt and parameters"]
    C --> D{"Password matches?"}
    D -->|No| E["Reject and throttle attempts"]
    D -->|Yes| F{"Hash needs upgrade?"}
    F -->|Yes| G["Generate new hash from just-verified password"]
    G --> H["New salt + current iterations/algorithm"]
    H --> I["Conditional update to avoid overwrite"]
    F -->|No| J["Keep current hash"]
    I --> K["Proceed to MFA/session"]
    J --> K
```

For example, suppose the old system used 200,000 iterations and the new config uses 600,000. The right steps are:

1. Verify the password using **200,000 rounds** and the stored salt.
2. Once verified, compute a new PBKDF2 hash at **600,000 rounds with a new random salt**.
3. Save the new hash and metadata via a safe conditional update.

You cannot take an old PBKDF2 output and simply "run 400,000 more HMAC rounds" to match standard 600,000-round PBKDF2. Because PBKDF2 XORs intermediate values, **the old verifier is insufficient to derive the new verifier** without the original password.

### 8.2. Migrating From PBKDF2 to Argon2id

When an organization can deploy modern memory-hard password hashing, it can migrate gradually to Argon2id. The system must still identify old hashes via **trusted format/metadata**, verify properly using PBKDF2-HMAC-SHA256, and create a new Argon2id hash after a valid login.

For accounts that have not logged in for a long time, policy may require a password reset. Reset flows use single-use, short-lived random tokens over verified channels; **never** send back an old password.

Do not weaken security during migration: replacing high-iteration PBKDF2 with Argon2id configured with overly tiny memory without evaluating effectiveness may miss the goal. Benchmark algorithms against CPU/RAM budgets, concurrent load, and offline guessing resistance.

### 8.3. Does Pepper Replace Iterations?

**No.** A pepper is an optional secret stored outside the database, adding a barrier when only hashes leak while the secret remains safe. Peppers require key management, access controls, and rotation/loss-recovery planning. If the pepper leaks alongside the database, PBKDF2 still needs sufficient iterations and users still need hard-to-guess passwords. Unique salts cannot be dropped either.

## 9. PBKDF2-HMAC-SHA256 Across the Entire Login Flow

Password hashing is one part of an authentication system, not the entire security layer.

| Stage | What to do | Mistakes to avoid |
| --- | --- | --- |
| **Registration** | Enforce sufficient length, block common/breached passwords; generate CSPRNG salt; hash with current iterations | Storing `SHA256(password)` for speed or storing plaintext passwords |
| **Login** | Verify with stored algorithm, salt, iterations; safe comparison; rate limit | Trusting client-sent iteration settings; revealing which emails have accounts |
| **MFA/session** | Require appropriate second factors; issue sessions and protect refresh tokens | Treating a correct password as enough to bypass other auth factors |
| **Password change** | Re-authenticate when needed; hash new password with fresh salt and current config; consider session revocation | Editing only iterations in the old record |
| **Forgot password** | Single-use, short-lived random reset token over a verified channel; store new hash | Trying to "decrypt" PBKDF2 or auto-disabling MFA |
| **Database leak** | Assess algorithm, iterations, password quality, blast radius; incident response | Assuming salt or very high rounds make weak passwords unguessable |
| **Upgrades** | Verify accurately against historical config, rehash once valid password is known, monitor remaining legacy hashes | Changing algorithm in metadata without re-deriving from the password |

**Online vs. offline:** rate limits and login controls throttle API calls; they **do not directly limit** an attacker's program testing PBKDF2 against a database copy. Conversely, PBKDF2 with high iterations makes each check CPU-expensive, yet does not replace MFA, phishing defense, session security, or reset tokens.

### Implementation Bugs Worth Testing For

- Two accounts with the same password and different salts must produce different verifiers.
- Valid passwords must verify against historical metadata; wrong passwords must fail.
- Flipping one byte in the verifier or salt must fail verification.
- Unicode inputs and whitespace must be handled consistently; never `trim()` passwords.
- `iterations=0`, negative numbers, oversized values, invalid Base64, and unsupported algorithms must be safely rejected.
- Malformed data must never trigger unbounded CPU consumption or log passwords.
- Rehashing must occur only after successful verification without overwriting concurrent password changes.
- Repeated failed logins must be throttled without leaking whether a user exists.
- Password changes or resets must not bypass MFA or leave old sessions active against policy.

## 10. Scenario and Self-Check Questions

A learning platform has 100,000 accounts. The service uses `PBKDF2-HMAC-SHA256` with independent 16-byte salts and `iterations=100000`. The dev team proposes raising it to `600000` because a database backup once had misconfigured read permissions. Someone else claims adding a pepper alone is enough; ops worries CPU will overload during peak login hours.

### Analyzing the Path Forward

1. **Assess the data incident:** determine whether the database backup was actually accessed unauthorizedly, the scope of exposed hashes, the risk of guessed passwords, and required notifications/resets. Raising iterations does not "revoke" passwords an attacker already cracked.
2. **Review current configuration:** check maintained guidance, measure single-hash runtime and concurrent load when raising iterations; pick a configuration suited to real capacity.
3. **Protect operations:** enforce login quotas, concurrency caps, and CPU monitoring. Never silently lower iterations when the server is busy.
4. **Upgrade roadmap:** retain legacy verifiers with historical iterations; after valid verification, rehash with a fresh salt and current iterations. For accounts inactive for long periods, consider resets.
5. **Evaluate future algorithm:** if not required to stay on PBKDF2, consider migrating gradually to Argon2id for memory hardness; if PBKDF2 is required for standards and compatibility, prioritize proper rounds and layered controls.
6. **Pepper is optional:** meaningful only when the secret is truly protected outside the database with management/rotation processes; does not replace salts and iterations.

### Self-Check Questions

1. Why is `SHA256(salt || password)` not equivalent to `PBKDF2-HMAC-SHA256` even though both may use SHA-256?
2. In the PBKDF2 formula, where does the salt appear and how does `U2` depend on `U1`?
3. How does raising `iterations` from 100,000 to 600,000 change relative HMAC work, and why shouldn't real latency be treated as a universal constant?
4. Why does PBKDF2 lack the memory hardness of Argon2id/scrypt despite running many HMAC rounds?
5. Must salts be kept secret? Why should two accounts with the same password use separate salts?
6. Why must PRF, iterations, and salt be stored in password hash metadata?
7. Can a PBKDF2 hash be upgraded simply by editing the iteration count in the stored string?
8. When raising iterations, what performance and DoS risks must the server evaluate?
9. When is PBKDF2-HMAC-SHA256 more suitable for compatibility, and what else is required to deploy under specific FIPS mandates?
10. Why does a system with strong PBKDF2 still need MFA, rate limiting, recovery controls, and session management?

**Takeaway:** PBKDF2-HMAC-SHA256 iterates HMAC-SHA256 to raise **CPU cost per password guess**, paired with **unique random salts** and iteration metadata stored alongside the verifier. It is standardized and broadly compatible, yet **not memory-hard**; for new systems, Argon2id is usually preferred when suitable. To use PBKDF2 safely, pick iterations from current guidance and benchmarks, handle inputs consistently, control load, rehash after valid logins, and protect the full authentication flow.

### References

- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — definition of PBKDF2, `U_j`/`T_i` structure, and parameters.
- NIST, [SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — PBKDF principles and parameter selection for key derivation; verify scope of applicability.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — guidance on password storage, PBKDF2-HMAC-SHA256, salts, work factors, and Argon2id.
- Python, [`hashlib.pbkdf2_hmac()` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — PBKDF2 API in the standard library.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on authentication, passwords, and complementary defenses.
