# Changing Memory Cost

A service has stored millions of password verifiers using Argon2id with `memory_cost=19456` KiB. After evaluating threats from specialized GPUs and measuring performance on new servers, the security team wants to increase the memory cost for passwords created going forward. They change the configuration to `65536` KiB and deploy. The tough questions are: **do old verifiers automatically become stronger, which accounts need their hashes recomputed, can older node versions verify the new hashes, and can the system withstand the RAM load when thousands of users log in at once?**

**Changing memory cost** is a form of *parameter upgrade*: adjusting the amount of memory a password hash derivation algorithm uses per computation. For Argon2id, the `m` parameter is recorded in the verifier; for scrypt, memory cost depends primarily on `N` and `r`. The goal is to raise the cost of an **offline password guessing** attack while keeping **verification, login, password change, and recovery** working properly without exhausting RAM.

The lesson **"Changing memory cost"** belongs to the **Parameter upgrade** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords safely against offline guessing risks, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; and practicing salting, work factors, hash upgrades, and login flow protection. The focus here is **evaluating memory cost, updating configuration, upgrading old verifiers via controlled lazy rehashing, and safely deploying across multiple nodes**.

## 1. What Is Memory Cost and Why Care?

Password hashing needs not only unpredictable outputs, but also to make each candidate password guess by an attacker **resource-intensive**. Fast hash functions like single-round SHA-256 are designed for high-speed computation; therefore, they are unsuitable for storing human-chosen passwords.

A **memory-hard password KDF** requires a significant region of memory per computation. An attacker trying to test millions of candidates in parallel must balance RAM/VRAM capacity, memory bandwidth, chips, power, and time. Raising memory cost can make parallelization on specialized hardware more expensive; actual gains still depend on other parameters and the attack model.

| Defense layer | Threat mitigated | What it does not solve on its own |
| --- | --- | --- |
| **Unique random salt** | Shared precomputation/rainbow tables, leaking password equality across records | Does not make each guess memory-intensive if the KDF is weak |
| **Argon2id/scrypt memory cost** | Increases memory resources needed per offline guess | Does not limit bots calling the login API |
| **Time/work factor** | Increases computational work per attempt | Does not replace salts or session controls |
| **Rate limiting** | Reduces *online* attempts and protects KDF capacity | Does not prevent offline guessing once the DB is stolen |
| **MFA/passkeys** | Reduces account takeover via known passwords alone | Does not replace secure verifier storage |
| **Changing leaked passwords** | Invalidates a secret already known to attackers | Cannot be achieved by rehashing the same password |

**It does not follow that "more RAM is always better".** Too low a memory cost makes offline attacks cheaper; too high a cost can turn the login API itself into a RAM-exhaustion target or inflate p99 latency. Configuration must match system budgets and threat models, not blindly copy numbers from another machine.

## 2. Distinguishing Memory, Time, and Parallelism in Argon2id

An Argon2id password verifier can carry these parameters:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded-salt>$<encoded-hash>
          |     |         |   |
          |     |         |   +-- p: degree of parallelism / lanes
          |     |         +------ t: number of passes/time cost
          |     +---------------- m: memory cost, in KiB
          +---------------------- algorithm version
```

Strings `<...>` are illustrative placeholders, not real hashes.

| Parameter | Role | Unit and meaning | Notes when tuning |
| --- | --- | --- | --- |
| `m` / `memory_cost` | Argon2 memory budget | **KiB**, not bytes or MiB | `65536 KiB = 64 MiB`; raising `m` impacts RAM and bandwidth |
| `t` / `time_cost` | Number of memory passes | Integer, not milliseconds | Raising `t` also increases CPU/memory time |
| `p` / `parallelism` | Number of lanes/degree of parallelism | Integer | Does not mean each lane allocates an extra `m` MiB; total memory is configured via `m` |
| `salt_len` | Length of fresh salt | Bytes | Fresh salt when creating verifier; not memory cost |
| `hash_len` | Length of derived hash | Bytes | Increasing hash length does not add memory-hardness |
| `v` | Argon2 version | E.g. `19` in PHC | Not an input policy or credential version |

**Important reading tip:** `memory_cost=65536` in `argon2-cffi` equals roughly 64 MiB per computation, **not 65536 MiB**. Actual process memory can be higher due to runtime, threads, allocators, and overhead. Similarly, `p=4` does not simply mean 4 × 64 MiB for one hash; `m` is the total algorithmic memory budget per the Argon2 model, while parallelism affects lane splitting, CPU, and execution.

Hashing can enforce validity constraints across parameters (such as minimum memory relative to lane count). Let the library enforce algorithmic rules and **check policy/resource budgets** before passing parameters read from stored data.

## 3. Changing Memory Cost Does Not Alter Stored Verifiers

Suppose an application has:

```text
Policy OLD:
    algorithm = Argon2id
    m = 19456 KiB
    t = 2
    p = 1

Policy NEW:
    algorithm = Argon2id
    m = 65536 KiB
    t = 3
    p = 1
```

If you change `PasswordHasher(memory_cost=65536, ...)` on the server, **existing stored password verifiers still carry old parameters**, such as `m=19456`. Changing configuration only governs the algorithm/cost of **newly created hashes**.

| Event | Does the old hash change automatically? | Action required |
| --- | --- | --- |
| Increasing memory cost config variable | **No** | Ensure both old and new verifiers can be verified |
| User logs in successfully against old hash | **Not automatically** | Can rehash from the verified password |
| Updating `memory_cost` column in DB via SQL | **No, and wrong** | Never edit old metadata without a new derived hash |
| New user registration | Gets new verifier | Hash under new policy with fresh random salt |
| Valid user password change/reset | Gets new verifier | Hash new password under current policy |
| Old password was leaked in plaintext | Rehashing is insufficient | Must require **changing to a different password** and check sessions per threat model |

**You cannot compute a new Argon2id verifier with a higher memory cost solely from the old salt and hash.** Password hashing is one-way; you must have the candidate password and verify authorization. Generating a new verifier from a **verified matching password** is the *lazy rehash* approach; when no valid password is available, use recovery/reset rather than "re-hashing the hash".

## 4. Threat Model Before Deciding to Increase RAM

Do not change memory cost just because a new number appeared in a blog post. Document these assumptions:

1. **Leak vectors:** what is the risk of an attacker reading the verifier database, backups, logs, or snapshots? Could salts/metadata and all hashes be exposed?
2. **Password strength:** can users pick weak passwords or reuse leaked ones, or are there blocklists, password managers, MFA?
3. **Attacker hardware:** GPUs/ASICs/high-memory rigs, parallelization capabilities, and duration of hash possession.
4. **Defensive resources:** number of web workers/pods, RAM per pod, CPU quota, p95/p99 login latency, login bursts, credential stuffing resistance.
5. **Operational guarantees:** required requests/s, multi-region deployments, older hardware, rollback capability.
6. **Compatibility:** which Argon2id/bcrypt/scrypt/PBKDF2 hashes exist, which Unicode input policies apply, are there distinct peppers/versions?
7. **Compliance constraints:** does the organization mandate specific configurations or algorithm families, such as PBKDF2 in assessed environments?

A decision table:

| Observation | Priority direction |
| --- | --- |
| Current Argon2id is too light relative to guidance and benchmarks | Evaluate raising `m` alongside suitable `t,p` |
| KDF is causing pod OOMs at peak hours | Improve admission/concurrency and capacity before raising `m` |
| Common passwords are being reused | Blocklists, MFA, comms, warranted resets; raising `m` alone is insufficient |
| Old bcrypt/PBKDF2 verifiers have low cost | Migrate via legacy adapter → current Argon2id when valid password is presented |
| Privileged accounts require high protection | Consider risk controls, passkeys/security keys, strong policies and recovery alongside password hashing |
| Old JWTs are not revoked after reset | Fix session architecture; memory cost does not fix this bug |

**Memory-hardness raises attack costs**, not an "absolute shield" when an adversary already knows the password or can exploit weak recovery channels.

## 5. Estimating RAM Before Benchmarking

A rough calculation:

\[
\text{Concurrent KDF RAM} \approx C \times m
\]

where `C` is the **number of Argon2 operations executing concurrently** in the same memory scope, and `m` is the memory cost converted to MiB. This is a **working memory estimate**, not total process resident memory.

| Memory cost per op | 4 concurrent ops | 12 concurrent ops | 32 concurrent ops |
| --- | ---: | ---: | ---: |
| 19 MiB | 76 MiB | 228 MiB | 608 MiB |
| 64 MiB | 256 MiB | 768 MiB | 2 GiB |
| 128 MiB | 512 MiB | 1.5 GiB | 4 GiB |
| 256 MiB | 1 GiB | 3 GiB | 8 GiB |

The cells above exclude web frameworks, Python/JVM/Node runtimes, garbage collectors, other threads, buffers, page cache, and cgroup limits. **Do not set `C` = concurrent login requests if only a fraction run KDF; nor set `C` = CPU cores when the KDF queue is unbounded.** Measure actual parallel executions and memory thresholds.

### Pod Budgeting Example

Suppose a pod has a 2 GiB RAM limit, where:

- 600 MiB is reserved for runtime, request buffers, DB clients, and other components;
- 300 MiB is a **safety margin** for variance/overhead;
- roughly 1,148 MiB remains as the KDF memory budget (simplified estimate).

If each Argon2id operation is configured at 128 MiB, the concurrency limit based purely on division is:

```text
floor(1148 MiB / 128 MiB) = 8 KDF ops
```

The number **8 is only a rough upper bound**. Use actual benchmarks and potentially pick a lower cap to protect p99, CPU quota, RSS, and other tasks. Initializing a semaphore with `max=32` because the pod has 32 vCPUs while RAM is insufficient can OOM the system even before CPU throughput saturates.

### Risk of a "Rehash Storm"

After raising memory cost, each login for an old account may execute:

1. **Verify** with old memory;
2. **Rehash** with new memory;
3. **CAS UPDATE** to DB.

During a wave of concurrent user logins, KDF demand climbs steeply. **Do not run old verifications and new rehashes in parallel without bounds**. You can defer hash upgrades under high load, provided authentication/state accuracy is maintained and there is a plan to complete migration.

## 6. Benchmarks Must Measure Both Latency and Concurrent Load

Timing `hash()` once on a laptop and concluding "128 MiB RAM only takes 100 ms" is insufficient. Benchmark **on production-like hardware and quotas**, with realistic request mixes and scenarios:

| Measurement group | What to collect |
| --- | --- |
| **Single hash** | p50/p95/p99 verifier creation time per `m,t,p` config |
| **Verify old and new hashes** | Latency, RAM, CPU, preflight/dispatch overhead |
| **Normal login without rehash** | Total latency, DB, and MFA orchestration |
| **Login with lazy rehash** | Two KDF ops, DB CAS conflicts, burst effects |
| **Password change/reset** | New hash, token/grant transaction, session invalidation |
| **Concurrent load** | Behavior by active KDF count, throughput, queue wait, backpressure |
| **Abuse / credential stuffing** | Requests across many accounts, nonexistent accounts, dummy verifiers |
| **Node/pod pressure** | RSS/peak RAM, cgroup OOMs, swap, CPU throttling, GC pauses |
| **Cold start / scaling** | When scaling pods up, is total RAM and limiter coordination sufficient? |

**Define the budget** before benchmarking: p95/p99 targets (per product UX), logins/s capacity, max RAM, timeouts, and acceptable rate-limited share. Acceptable latency on an internal employee portal may differ from a large consumer service.

### Test Matrix Instead of One-Dimensional Testing

A test matrix might include:

| Scenario | `m` (MiB) | `t` | `p` | Evaluation goal |
| --- | ---: | ---: | ---: | --- |
| A — historical baseline | 19 | 2 | 1 | Old verifier performance |
| B — raise memory | 64 | 2 | 1 | Isolated impact of `m` |
| C — raise time | 64 | 3 | 1 | Tradeoff between `m` and `t` |
| D — raise memory further | 128 | 3 | 1 | RAM load, latency, and throughput |
| E — change parallelism | 64 | 3 | 2 | Effect of `p` on real host |

**This is a LAB matrix, not a mandatory upgrade roadmap.** Configurations must satisfy Argon2 validity conditions and active security policy; benchmark results determine the choice.

### Do Not Assume "More RAM Means Exactly X Times Safer"

Going from `m=64 MiB` to `m=128 MiB` roughly doubles the algorithmic memory budget per computation, but **does not mean attack cost increases by exactly two times** in all environments. Optimizations, time-memory tradeoffs, hardware types, and `t,p` combinations affect outcomes. Security assessments should rely on research and threat levels, not treating RAM multiplication as a promise of exact extra bits of security.

## 7. Versioned Policy Configuration Instead of Scattering Constants

An application can store:

```text
CURRENT_HASH_POLICY_ID = "argon2id-m64-t3-p1-v1"

new_verifier:
    algorithm = argon2id
    version   = 19
    m         = 65536  # KiB
    t         = 3
    p         = 1
    salt_len  = 16     # bytes
    hash_len  = 32     # bytes

accepted_legacy_verifiers:
    argon2id with reviewed resource bounds
    bcrypt variant/cost supported by adapter
    scrypt N/r/p supported by adapter
    PBKDF2-HMAC algorithm/iterations supported by adapter
```

**Two distinct concepts:**

- **New-hash creation policy:** an approved configuration used by `hash_new()` from rollout onward.
- **Old-hash read/verify policy:** the set of algorithms/formats/params permitted for verification, including previously stored legacy hashes, bounded within **safe resource limits**.

If `hash_new()` is switched to `m=128 MiB` while the **verifier preflight** on some nodes still caps `m <= 64 MiB`, users creating/changing passwords on new nodes may be **unable to log in on old nodes**. Therefore, rollout order must establish **read/verify capability** before changing creation policy.

**Do not store a `memory_cost` number in the DB and let clients substitute another value**. Verification parameters come from server-managed stored verifiers and must be parsed/bounded; creation configuration lives server-side, approved via release policy.

## 8. Argon2id PHC Format and Principles for Reading Old Hashes

Argon2id typically uses the self-describing PHC format. Synthetic examples:

```text
OLD: $argon2id$v=19$m=19456,t=2,p=1$<salt-old>$<hash-old>
NEW: $argon2id$v=19$m=65536,t=3,p=1$<salt-new>$<hash-new>
```

In both cases, the verify function must:

1. Read the credential record from the repository and its **input policy** (e.g., raw UTF-8 or NFC) if the app versions input handling.
2. **Validate format/algorithm/version and resource bounds** of the PHC before passing it to the library.
3. Apply password normalization/encoding matching **that record's policy**.
4. Call `PasswordHasher.verify(saved_phc, candidate)`. The library uses `m,t,p,salt` from the stored PHC; **never generate a new salt during verification**.
5. Distinguish mismatch from corrupt verifiers/library errors. **Only after MATCH** consider upgrading and allow orchestration to continue MFA/session steps.

**Never edit `m=19456` to `m=65536` inside an old PHC string.** The derived hash was computed with `m=19456`; altering the parameter breaks verification.

### Do Not Use Regex as Final Cryptographic Validation

Preflight can use a tested parser/regex or PHC decoder to **read cost bounds**. However, a parser does not replace the Argon2id library:

- Limit PHC length, alphabet, parameter counts/lengths, salt, and hash.
- Accept only allowlisted algorithms/versions.
- Check whether `m,t,p` are valid and within the RAM/CPU budget.
- If the format is corrupt, **fail closed**; do not guess a "close" hash type.
- After preflight, still run `verify()` from an approved library.

If a legacy verifier has a lower cost than creation policy, it **can still be verified** to migrate. Conversely, a verifier with `m` far exceeding allowed limits must be flagged for investigation or guided recovery; never let tampered metadata force a server to allocate unbounded RAM.

## 9. Python: Illustrating Memory Cost Policy with argon2-cffi

The example below uses `argon2-cffi`. It shows **a new hasher configuration still verifying an old hash**, detecting the need to upgrade cost, and generating a new verifier with a fresh salt once the password matches.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


@dataclass(frozen=True)
class KdfPolicy:
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_len: int = 16
    hash_len: int = 32

    def build_hasher(self) -> PasswordHasher:
        return PasswordHasher(
            type=Type.ID,
            memory_cost=self.memory_kib,
            time_cost=self.time_cost,
            parallelism=self.parallelism,
            salt_len=self.salt_len,
            hash_len=self.hash_len,
        )


LEGACY = KdfPolicy(memory_kib=19456, time_cost=2, parallelism=1)
CURRENT = KdfPolicy(memory_kib=65536, time_cost=3, parallelism=1)

legacy_hasher = LEGACY.build_hasher()
current_hasher = CURRENT.build_hasher()

# Use synthetic password for LAB only; never print production secrets.
password = "Practice-Password-Only-2026!"
old_verifier = legacy_hasher.hash(password)

# Hasher with NEW config still reads OLD params from stored PHC.
assert current_hasher.verify(old_verifier, password)

# NEW policy recognizes the old verifier needs an upgrade.
assert current_hasher.check_needs_rehash(old_verifier)

# Only hash from the known-good password because we just verified MATCH.
new_verifier = current_hasher.hash(password)  # Fresh salt.
assert current_hasher.verify(new_verifier, password)
assert not current_hasher.check_needs_rehash(new_verifier)
assert old_verifier != new_verifier
```

**Do not confuse this test with login authorization:** in real apps, password MATCH is only one step. Check account state, MFA, forced-change flags, and session policy. More importantly, `check_needs_rehash` compares library policy/algorithm/salt/hash lengths; it **does not decide whether a user must change a compromised password**.

### How to Handle a Password Mismatch?

```python
def verify_password_only(stored_phc: str, candidate: str) -> bool:
    # MUST run bounds/format preflight before calling this function.
    try:
        current_hasher.verify(stored_phc, candidate)
    except VerifyMismatchError:
        return False  # Password mismatch.
    except (InvalidHashError, VerificationError):
        # Corrupt verifier/technical error: fail closed with separate telemetry.
        return False
    return True
```

In production, returning `False` in both cases may be an appropriate **external response** to prevent enumeration; **in internal telemetry**, distinguish wrong passwords from corrupt verifiers, exceeded resource bounds, and dependency errors. Catch `VerifyMismatchError` **before** `VerificationError` since mismatch is a more specific case.

## 10. Preflight Memory Cost Limits Before Calling KDF

When verifiers reside in a database, never assume every byte is always valid. Data can be corrupted, imported from a malformed legacy system, or altered by an actor with write access. A verifier with `m=999999999` could make a node attempt to allocate RAM far beyond its budget.

A **resource gate** must validate format and allowed bounds **before** invoking Argon2id. The Python example below only illustrates preflight for current Argon2id format; production should use a tested parser/validator and separate rules for legacy formats.

```python
import re
from dataclasses import dataclass
from enum import Enum


PHC_ARGON2ID = re.compile(
    r"\$argon2id\$v=(?P<v>\d{1,3})"
    r"\$m=(?P<m>\d{1,9}),t=(?P<t>\d{1,3}),p=(?P<p>\d{1,3})"
    r"\$(?P<salt>[A-Za-z0-9+/]{16,128})"
    r"\$(?P<digest>[A-Za-z0-9+/]{16,128})"
)


class PreflightStatus(str, Enum):
    ACCEPTED = "accepted"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"
    COST_REJECTED = "cost_rejected"


@dataclass(frozen=True)
class ResourceBounds:
    # These are LAB policies, not global standard limits.
    min_memory_kib: int = 8192
    max_memory_kib: int = 262144
    min_time: int = 1
    max_time: int = 8
    min_parallelism: int = 1
    max_parallelism: int = 4


def preflight_argon2id(phc: str, bounds: ResourceBounds) -> PreflightStatus:
    if not isinstance(phc, str) or len(phc) > 512:
        return PreflightStatus.INVALID
    if not phc.startswith("$argon2id$"):
        return PreflightStatus.UNSUPPORTED

    match = PHC_ARGON2ID.fullmatch(phc)
    if match is None:
        return PreflightStatus.INVALID
    if int(match["v"]) != 19:
        return PreflightStatus.UNSUPPORTED

    memory = int(match["m"])     # KiB
    passes = int(match["t"])
    lanes = int(match["p"])

    if not (
        bounds.min_memory_kib <= memory <= bounds.max_memory_kib
        and bounds.min_time <= passes <= bounds.max_time
        and bounds.min_parallelism <= lanes <= bounds.max_parallelism
        and memory >= 8 * lanes
    ):
        return PreflightStatus.COST_REJECTED

    # Preflight only confirms structure/cost per policy.
    # The Argon2 library must still perform final format and cryptographic hash verify.
    return PreflightStatus.ACCEPTED


LAB_BOUNDS = ResourceBounds()
assert preflight_argon2id(old_verifier, LAB_BOUNDS) is PreflightStatus.ACCEPTED
assert preflight_argon2id(new_verifier, LAB_BOUNDS) is PreflightStatus.ACCEPTED
```

**Limitations of the illustrative code:**

- Regex does not replace a production PHC parser: encoding, decoded salt/hash lengths, format compatibility, and library rules must also be checked.
- `m` and `t` may be algorithmically valid yet **disallowed under a small cluster's RAM/CPU budget**. Policy should reflect real deployment capacity.
- Do not set `bounds.max_memory_kib` equal to **current** cost if legacy records created at higher cost exist. Design a dedicated adapter or safe recovery path instead.
- Never lower the active `memory_cost` simply because a low-cost legacy verifier is encountered. Reading a weak hash to upgrade it does not mean **creating new hashes** with that same weak cost.
- If production uses a pepper/Unicode input policy, that requires separate metadata and logic; parsing `m,t,p` alone is insufficient for accurate verification.

**Never modify PHC during preflight** like `if m > allowed: m = allowed`: the verifier was generated from a specific parameter tuple. Silently lowering `m` before verifying is both mathematically wrong and masks data corruption or resource-exhaustion attacks.

## 11. Lazy Rehash: Raising Cost When the User Logs In Correctly

**Lazy rehash** upgrades work factors or algorithms without needing passwords in bulk. When a user logs in:

1. Read the verifier and metadata for **that specific credential**.
2. Verify the password using the **stored** algorithm and parameters.
3. If `MATCH`, check if current policy calls for an upgrade.
4. If so, **generate a new verifier from the matched password** with current cost and a fresh salt.
5. Write the new verifier **conditionally** using `credential_version` or matching the old hash value.
6. If CAS fails, **do not overwrite** newer data or treat it as a reason to skip MFA.

```mermaid
flowchart TD
    A[Receive login request] --> B[Admission / rate limit / input bounds]
    B --> C[Read verifier and input_policy for account]
    C --> D[Preflight format + m,t,p bounds]
    D --> E[Verify with stored params]
    E --> F{Password MATCH?}
    F -->|No| G[Generic rejection; appropriate telemetry]
    F -->|Yes| H[Check account state and MFA policy]
    H --> I{Policy needs rehash?}
    I -->|No| J[Proceed with auth / session management]
    I -->|Yes| K{Sufficient KDF budget for rehash?}
    K -->|No| L[Keep old verifier, record metric, try next time]
    K -->|Yes| M[Hash verified password with new m + fresh salt]
    M --> N[CAS verifier + input_policy + version]
    N --> O{Commit succeeded?}
    O -->|Yes| J
    O -->|No| P[Do not overwrite; evaluate new state]
    L --> J
    P --> J
```

**This is a conceptual diagram.** A successful match against an old password **must not automatically grant a full session** if MFA is incomplete, the account has a forced password change, or the credential changed mid-request. Depending on the threat model, you can **rehash after all authentication factors succeed**, or use synchronous conditional handling. If deferring rehash, **do not persist plaintext passwords in durable queues** to hash after the request finishes.

### When Should You Not Rehash?

- Password **does not match**, verifier is **invalid**, or account cannot be properly verified.
- The user has been required to **change a leaked password**. Rehashing the same leaked password **does not** make it safe.
- KDF budget is at threshold and running another hash risks OOM; defer per policy, do not drop limiters.
- Auth flow detects a changed credential version or security event, so the old hash is no longer current.
- Legacy input policy is unknown; do not silently apply new normalization defaults without proper verification.
- Legacy algorithm is not on the allowlist; investigate/migrate via an authenticated channel, never fall back to SHA-256.

## 12. CAS/Transaction: Preventing Overwriting a New Password While Raising Cost

An easy-to-hit race condition:

```text
T0: DB holds verifier H0 (m=19456), credential_version=7.

Login:
    reads H0/v7, verifies current password matches,
    begins computing H1 (m=65536) to raise memory cost.

Password reset:
    user completes authorized recovery,
    creates NEW password and verifier H2 (m=65536),
    updates DB to H2/v8.

Login:
    if unconditional UPDATE verifier=H1
    -> OVERWRITES H2, restoring the old password!

CAS:
    UPDATE ... WHERE credential_version=7
    -> 0 rows because DB is already v8; H1 is discarded.
```

### Conditional SQL Update for Verifier

```sql
-- PostgreSQL example. Call only after password matches
-- and new verifier has been computed in trusted memory.
UPDATE password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :previous_phc
RETURNING credential_version;
```

**Handling rules:**

- **1 row updated, transaction commits**: cost upgrade succeeded.
- **0 rows updated**: version/hash likely changed via change/reset/recovery or another flow. **Never retry with an unconditional UPDATE**.
- DB error on UPDATE: do not save plaintext to "retry later"; record error metrics and handle account safely.
- For same-password rehashing, **do not update `password_changed_at`**, clear `password_change_required`, or bump `auth_epoch` unless policy explicitly specifies otherwise.
- When security flags or events change concurrently, orchestration must **re-check auth epoch and state** before issuing a session, rather than relying solely on rehash results.

A **real password change** transaction requires additional authorization checks, one-time tokens/grants, password policies, updating `auth_epoch`, forced-change flags, and audit/outbox entries. Never conflate password change with lazy rehash and accidentally allow a stale login request to mutate those security states.

### Sequence Diagram When Rehash Collides with Password Change

```mermaid
sequenceDiagram
    participant L as Login
    participant DB as Credential DB
    participant R as Reset/Change
    L->>DB: Read H0, v7, old m
    L->>L: Verify old password MATCH
    R->>DB: Read v7, check change authorization
    R->>R: Hash new password into H2
    R->>DB: CAS v7 -> H2, v8
    DB-->>R: Commit succeeded
    L->>L: Hash same old password into H1
    L->>DB: CAS v7 -> H1
    DB-->>L: 0 rows, conflict
    Note over L,DB: Do not overwrite H2 with H1
```

**CAS protects credential consistency**, but does not by itself replace session protections, rate limiters, MFA, or recovery proofs.

## 13. Python: Coordinating Conditional Upgrade (Repository Pseudocode)

The snippet below separates **cryptographic core** from **repository and auth orchestration**. The `repo`, `admission`, and `session_policy` APIs are assumed interfaces. Crucially, verify and rehash must not self-authorize access, and writes must use CAS.

```python
from dataclasses import dataclass
from enum import Enum
import unicodedata


class UpgradeStatus(str, Enum):
    NO_MATCH = "no_match"
    MATCH_NO_UPGRADE = "match_no_upgrade"
    MATCH_UPGRADED = "match_upgraded"
    MATCH_DEFERRED = "match_deferred"
    MATCH_CONFLICT = "match_conflict"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class CredentialRecord:
    account_id: str
    password_verifier: str
    input_policy: str
    credential_version: int
    auth_epoch: int


def normalize_for_record(password: str, policy: str) -> str:
    if policy == "utf8-nfc-v1":
        return unicodedata.normalize("NFC", password)
    if policy == "utf8-raw-v0":
        return password
    raise ValueError("unsupported input policy")


def upgrade_after_verified_login(
    account_id: str,
    candidate: str,
    *,
    repo,
    admission,
    kdf_budget,
    session_policy,
) -> UpgradeStatus:
    # admission must enforce source/account/global limits BEFORE KDF.
    if not admission.allow(account_id):
        return UpgradeStatus.UNAVAILABLE

    record = repo.read_credential(account_id)
    if record is None:
        return UpgradeStatus.NO_MATCH

    # Must block overly expensive verifier cost BEFORE verify.
    status = preflight_argon2id(record.password_verifier, LAB_BOUNDS)
    if status is not PreflightStatus.ACCEPTED:
        return UpgradeStatus.UNAVAILABLE

    try:
        prepared_old = normalize_for_record(candidate, record.input_policy)
        current_hasher.verify(record.password_verifier, prepared_old)
    except VerifyMismatchError:
        return UpgradeStatus.NO_MATCH
    except (InvalidHashError, VerificationError, ValueError):
        return UpgradeStatus.UNAVAILABLE

    # Password MATCH is not enough to issue a session:
    # check account state/MFA/session in orchestration.
    session_policy.record_password_match(account_id, record.auth_epoch)

    needs_upgrade = (
        record.input_policy != "utf8-nfc-v1"
        or current_hasher.check_needs_rehash(record.password_verifier)
    )
    if not needs_upgrade:
        return UpgradeStatus.MATCH_NO_UPGRADE

    # Do not create a new hash when KDF budget is insufficient.
    # Real budgets must cover both verify and hash.
    if not kdf_budget.allow_additional_hash():
        return UpgradeStatus.MATCH_DEFERRED

    prepared_new = unicodedata.normalize("NFC", candidate)
    fresh_verifier = current_hasher.hash(prepared_new)  # Fresh salt.

    # repo API must guarantee atomic CAS and not update
    # password_changed_at/forced-change flags like a real password change.
    committed = repo.cas_rehash_credential(
        account_id=record.account_id,
        expected_version=record.credential_version,
        expected_verifier=record.password_verifier,
        new_verifier=fresh_verifier,
        new_input_policy="utf8-nfc-v1",
    )
    if not committed:
        # Orchestration must re-check auth_epoch/state;
        # do not default to issuing a session from stale password evidence.
        return UpgradeStatus.MATCH_CONFLICT
    return UpgradeStatus.MATCH_UPGRADED
```

**Important limitations:** the code above is **illustrative flow pseudocode and cannot run standalone** because repo/admission/budget/session APIs are undefined. It intentionally returns only a status; whether login is granted still depends on **auth orchestration** checking account state, MFA, and session policy. Real implementations must also bound input bytes, validate identifiers, protect nonexistent-account response timing, handle timeouts, and control concurrent KDFs.

**Ordering note:** check budgets before running *every* KDF operation, including verification. The snippet uses `admission.allow` before verify and `kdf_budget.allow_additional_hash` before new hash; production should use a **single bounded KDF execution wrapper** around both verify and rehash so two separate resource paths are not created.

If `MATCH_CONFLICT`, do not rely solely on the prior password verification result to issue a full session: a committed password reset may have rendered the earlier login attempt stale. Re-read credential/auth epoch and enforce appropriate re-authentication policy.

## 14. Multi-Node Deployment: Safe Rollout Order

A multi-version app deployment must handle the period when **old and new nodes serve requests concurrently**. The principled safe order:

```mermaid
flowchart TD
    A[Assess threat model + benchmark + capacity] --> B[Define current policy and accepted verifier bounds]
    B --> C[Deploy VERIFY support for old hashes and new cost to all nodes]
    C --> D[Canary + measure errors, p99, RAM, KDF concurrency]
    D --> E{New verifier supported by all nodes?}
    E -->|No| F[Do not enable new hash yet; fix compatibility]
    E -->|Yes| G[Enable hash_new with new memory cost for small scope]
    G --> H[Canary registration/change/reset + bounded rehash]
    H --> I{SLOs and security met?}
    I -->|No| J[Pause new hash creation / rehash; keep VERIFY for issued hashes]
    I -->|Yes| K[Expand rollout gradually and measure migration rate]
    K --> L[Maintain legacy verify adapter and sunset plan]
```

### Why Support Reading Before Writing?

Suppose:

- Node A already raised `memory_cost` to 128 MiB and enables new hash creation;
- Node B runs old preflight blocking all `m > 64 MiB`.

A user resets their password via Node A, then logs in via Node B and is rejected despite entering the right password. That is a **mixed-version deployment bug**, not a corrupt password hash. Therefore, canary registration, reset, change, login, and MFA paths across **all node types and regions** before turning on new-policy writes.

### Suggested Rollout Strategy

| Phase | Action | Checkpoint |
| --- | --- | --- |
| 0 — Inventory | Count verifiers by algorithm/memory cost/time/parallelism and input policy | Never log full verifiers or passwords |
| 1 — Read compatibility | Expand parser/allowlist for new cost, keep legacy verify | Nodes can read old and new hashes |
| 2 — Load benchmark | Test single, concurrent, stress, rehash storm | Peak RAM, p99, OOM, throughput within budget |
| 3 — Canary writes | Only a subset of users/new passwords use new cost | Login across all nodes, no rollback failures |
| 4 — Controlled lazy rehash | Enable rehash with quota and CAS | Upgrade rate rises, conflicts/errors within thresholds |
| 5 — Expansion | Increase traffic in waves | Stay within RAM/KDF budget |
| 6 — Long-tail strategy | Handle long-dormant accounts per policy | Do not force mass resets solely to raise cost without evaluation |

**Do not flip all of production based on a single benchmark passing p95.** Memory pressure depends on concurrency, scheduling, login volume, bot activity, and scaling dynamics.

## 15. Rollback: Lowering New Config Does Not "Downgrade" Already-Created Hashes

Suppose 20,000 verifiers were issued at `m=128 MiB`. Then a pool of nodes is found to have only 1 GiB RAM and cannot handle the load of verifying these hashes.

Doing:

```text
Set CURRENT_MEMORY_COST = 65536 KiB
```

**only causes new verifiers** (created from the policy change onward) to use 64 MiB; **the 20,000 verifiers already created with 128 MiB still require verification at `m=128 MiB`**.

Handling options by risk:

1. **Reduce/constrain concurrency** per node, add RAM capacity, or route requests to an appropriately sized pool.
2. **Pause lazy rehashing** to the higher cost while investigating, without breaking verification of already-issued verifiers.
3. **Ensure all nodes can still read the format and have enough RAM** for existing hashes before rolling back code.
4. If cost on issued verifiers genuinely must be lowered, a **valid password** is required to rehash under the new policy, or an authorized password reset workflow; never edit `m` in PHC.
5. Assess the security impact of lowering cost, and document the decision, scope, and expiration clearly; do not silently reduce it to hide capacity bugs.

**Rolling back hash creation policy does not roll back data.** That is why "verify first, write later" rollout order and sufficient operational RAM capacity are critical requirements.

## 16. Scrypt: Memory Cost Is Not a Single `m` Variable

Scrypt is also a memory-hard KDF, but interfaces typically use:

| Parameter | Role |
| --- | --- |
| `N` | CPU/memory cost, typically a power of 2 per API |
| `r` | Block size, affects memory |
| `p` | Parallelization/work factor |
| `salt` | Unique random value per verifier |
| `dklen` | Derived key/hash length |

A memory approximation for core scrypt is:

\[
\mathrm{memory}\ \approx 128\,N\,r\ \mathrm{bytes}
\]

Example:

```text
N = 2^14 = 16384, r = 8:
    memory ~ 128 * 16384 * 8 = 16 MiB

N = 2^15 = 32768, r = 8:
    memory ~ 32 MiB

N = 2^16 = 65536, r = 8:
    memory ~ 64 MiB
```

This is a **component memory estimate**, not actual RSS. Extra buffers, `p`, environment, and implementation details can make real memory/CPU differ. Python's `hashlib.scrypt` also takes `maxmem` to cap backend memory; `N,r,p` cannot be raised arbitrarily expecting the library to auto-balance.

### Example: Raising Scrypt Parameters With Recorded Metadata

```python
import hashlib
import secrets


def scrypt_hash_new(password_bytes: bytes, *, n: int, r: int, p: int):
    # Caller must check policy/cost/memory budget before calling.
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=128 * 1024 * 1024,  # LAB bound; not a universal standard.
    )
    return {
        "algorithm": "scrypt",
        "n": n,
        "r": r,
        "p": p,
        "salt": salt,
        "key": key,
    }


old_record = scrypt_hash_new(
    b"demo-password-only", n=2**14, r=8, p=1
)
# Do not update old_record["n"] to 2**16 to "upgrade"!
# Verify must use old_record n/r/p/salt and derived key.
# Only after verify MATCH create a new record with new n + fresh salt.
```

**Scrypt and Argon2id do not share configuration units**, so you cannot equate Argon2id `m=65536` with scrypt `N=65536` and claim equal memory or cost. Benchmark each algorithm individually.

## 17. Bcrypt and PBKDF2: No Argon2id-Equivalent Memory Cost

Bcrypt and PBKDF2 remain usable password hashing/KDF algorithms under appropriate conditions, but **neither has a `memory_cost` parameter with the same meaning as Argon2id**:

| Algorithm | Primary work factor | Can you "just raise memory cost"? |
| --- | --- | --- |
| **Argon2id** | `m,t,p` | **Has dedicated memory parameter** |
| **scrypt** | `N,r,p` | **Memory depends on parameter combination**, no Argon2id-like `m` |
| **bcrypt** | Logarithmic cost/`rounds` | No; raising cost primarily increases computational work |
| **PBKDF2-HMAC** | PRF + iteration count | No; raising iterations primarily increases CPU work |

If the requirement is to **introduce significant memory into offline guessing**, you cannot simply change `bcrypt rounds` and call it memory-hard like Argon2id. Where algorithm migration is permitted, design a **migration from bcrypt/PBKDF2 to Argon2id or scrypt** after valid password verification or authenticated reset. In environments mandated to use a specific algorithm, pick cost per applicable guidance rather than pretending there is an Argon2id-like memory cost.

**Traditional bcrypt has an input limit of about 72 bytes**; some libraries/versions truncate while others reject. When migrating bcrypt to Argon2id, understand encoding, Unicode handling, and legacy behavior rather than silently changing preprocessing and locking users out.

## 18. Unicode, Salt, Pepper, and Input Policy Versioning

Upgrading memory cost must still preserve the password input contract:

```text
stored verifier:
    algorithm = argon2id
    PHC m/t/p + salt + hash
    input_policy = utf8-raw-v0 or utf8-nfc-v1
    credential_version = v

verify:
    apply stored input_policy
    -> KDF(candidate, salt + m/t/p from old verifier)

rehash (only after MATCH):
    apply NEW input_policy
    -> KDF(candidate, fresh salt + new m/t/p)
    -> CAS verifier + input_policy + credential_version
```

If `é` was previously stored as `U+0065 U+0301` (decomposed) and the new system automatically applies NFC before **legacy verification**, that password may fail to match the old hash. **Do not conclude you need to adjust memory cost when the real bug is Unicode normalization.**

| Component | When upgrading memory cost |
| --- | --- |
| **Salt** | Generate fresh per rehashed verifier, store with hash |
| **Input normalization** | Verify per **old** policy, rehash per new policy after MATCH |
| **Pepper** | Do not rotate key/version merely because `m` changed; rotations need a separate plan |
| **Verifier algorithm/version** | Do not edit labels; use proper parser/adapter |
| **Credential version** | CAS to prevent overwriting new passwords |
| **Password changed timestamp** | Do not alter solely for same-password rehash |

Never save plaintext passwords or normalized copies in logs, tracing, or queues to "rehash gradually overnight". **You cannot rehash offline from an old verifier** without the candidate password; running a batch job editing `m` in the DB breaks correctness.

## 19. Protecting Login When Rehashing Multiplies KDF Operations

A login after a cost upgrade often involves **two expensive steps**: verifying with old `m` then hashing anew with new `m`. Attackers can spam accounts to exhaust CPU/RAM even without knowing passwords; failed verifications alone consume capacity.

A system needs to combine:

1. **Pre-KDF admission rate limits** by trusted client IP/prefix, attempted identifier, tenant, and global service.
2. **Bounded KDF worker pool** covering both verify and new hash; measure active count and peak RAM.
3. **Short, bounded queue**, timeouts, and backpressure; never persist plaintext passwords into queues.
4. **Verifier preflight** before allocating memory per `m,t,p`; anomalous cost data must fail closed.
5. **Quotaed rehash**: can prioritize normal logins and defer rehashing under high load, though never as an excuse to skip forced password changes for compromised accounts.
6. **MFA and account state** after password MATCH; never issue full sessions before all factors pass.
7. **Account enumeration monitoring** across response timing, error messages, status codes, and dummy verification paths.

### Dummy Verifiers and Memory

To reduce timing-based enumeration, some systems verify a **valid dummy verifier** for nonexistent accounts. When raising memory cost:

- If the dummy verifier keeps a very light cost, nonexistent-account timing may diverge significantly from new hashes.
- If the dummy verifier always uses the highest cost, requests targeting endless fake identifiers can cause **resource DoS**.
- Rate limiting, worker budgets, and dummy-policy selection must be evaluated together; you cannot promise API-wide constant-time behavior merely by running one dummy KDF.

Never generate a fresh dummy verifier on every unauthenticated request. In systems with mixed legacy costs, measure latency/timing and protect resources in the mixed state.

## 20. Metrics, Alerts, and Migration Completion Criteria

**Do not treat "updated the config" as equivalent to "the whole database has upgraded memory cost".** Track verifier ratios by stored parameters and runtime outcomes:

| Metric | Meaning and bounds |
| --- | --- |
| `verifier_memory_cost_distribution` | Record counts by `m`/policy; never log full PHCs |
| `password_verify_duration_ms` p50/p95/p99 | Latency verifying old/new hashes |
| `password_hash_duration_ms` p50/p95/p99 | Latency creating new hashes/lazy rehashing |
| `kdf_inflight`, `kdf_queue_depth` | Concurrency budget and backlog risk |
| `kdf_peak_rss_bytes` / OOM kills | Actual RAM pressure |
| `rehash_eligible_total` | Verifiers needing upgrade after match |
| `rehash_success_total` | Records successfully upgraded |
| `rehash_deferred_total` | Deferred due to high load or policy |
| `rehash_cas_conflict_total` | Contention with password change/reset or concurrent rehash |
| `verify_invalid_format_total` | Corrupt verifiers or incompatible parser/rollout |
| `verify_cost_rejected_total` | Verifiers outside resource bounds; requires investigation |
| `legacy_algorithm_count` | Remaining bcrypt/scrypt/PBKDF2 |
| `auth_failure_rate`, `MFA_failure_rate` | UX bugs, retries, wrong passwords, or takeover risks |

**Logs/metrics must not contain passwords, full verifiers, tokens, peppers, or TOTP seeds.** Algorithm/`m,t,p` metadata can be stored in access-controlled operational telemetry to chart migration; minimize tying it to specific accounts unless needed for investigation.

### What Does Rollout Completion Mean?

Must simultaneously achieve:

- Users with old verifiers can still verify.
- New verifiers are accepted by all nodes with no false preflight errors.
- Peak RAM, p99, KDF queues, throughput, and recovery operate within budget.
- Lazy rehash/cost migration progresses under control without causing overload.
- No stale sessions are authorized from concurrently changed passwords.
- A plan exists for **long-dormant accounts** without unwarranted mass resets.
- Rollback capability remains **able to read issued hashes**.

## 21. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking raising `memory_cost` in config upgrades DB hashes | Old hashes keep old `m` | Lazy rehash after verify MATCH or authorized reset |
| Editing `m` inside old PHC strings | Valid passwords no longer verify | Generate new verifier from valid password with fresh salt |
| Setting memory cost in MiB instead of KiB | Config off by 1000×, OOM or failure | Clarify units, test `65536 KiB = 64 MiB` |
| Multiplying `m` by `p` as if each lane uses full `m` | Wrong RAM estimate | Understand Argon2 memory model, measure real RSS |
| Raising `m` without bounding KDF concurrency | RAM/OOM under credential stuffing | Bounded pool, rate limit, canary, and capacity |
| Benchmarking a single hash on a laptop | Misses peak load and p99 data | Benchmark across concurrency levels and production conditions |
| New nodes create high-`m` hashes while old nodes block high `m` | Flaky user logins by node | Roll out **verify compatibility first** |
| Rolling back only by lowering new config | Already-issued hashes still need high RAM to verify | Capacity/compatibility plan for issued data |
| Parser accepts huge `m` verifiers | Resource exhaustion from corrupt/tampered data | Preflight budget before KDF |
| Parser blocks all low-`m` legacy hashes | Legacy users cannot log in to migrate | Separate verify allowlist and create policy |
| Script rehashing all passwords from stored hashes | Cannot recreate original passwords | Rehash only after verify or reset |
| Login rehash UPDATE without CAS | Overwrites recent password change/reset | Match `credential_version`/old verifier |
| Lazy rehash alters `password_changed_at` | Breaks audit history and rotation policies | Separate user secret change from storage upgrade |
| Exposed plaintext password merely rehashed with new `m` | Attacker still knows the password | Require a **new** password, handle sessions/MFA |
| Rehashing asynchronously via queue holding plaintext | Creates a durable secret store | Hash in request context/trusted worker, never persist secrets |
| Arbitrarily lowering cost on timeouts | Weakens protection without fixing root cause | Tune admission, capacity, and reviewed policy |
| Treating bcrypt/PBKDF2 time cost as memory cost | Wrong algorithmic model | Benchmark/select proper KDF and migrate under control |
| No alerts for CAS conflicts or malformed verifiers | Persistent data corruption or race bugs | Metrics and safe internal error codes |

## 22. Real-World Scenarios

### Scenario A — New Configuration Only Applies to New Accounts

The deployment team raises memory cost to 128 MiB, yet DB inspection shows 90% of verifiers still have `m=19 MiB`.

**Analysis:** this is normal if only the new-hash creation policy changed. Enable controlled lazy rehash after valid verify; do not edit old metadata and do not force all users to reset solely for storage cost without separate risk assessment.

### Scenario B — Hash Created on Node A Fails Verification on Node B

Node A accepts `m=128 MiB`, but Node B has preflight `max_memory=64 MiB`. Logins succeed or fail depending on the load balancer.

**Analysis:** wrong rollout order. Enable reading/verifying the new cost on all nodes before turning on hash creation with the new policy. Test registration/reset/change and login across every node type.

### Scenario C — RAM Spikes After Deployment

A server with 2 GiB RAM allows 32 concurrent 128 MiB Argon2id ops. The node OOMs when bots generate a login burst.

**Analysis:** theoretical KDF working memory alone is ~4 GiB, exceeding the pod limit before overhead. Lower concurrency/queue limits, scale capacity, rate limit before KDF, and re-benchmark. Never run unbounded KDFs directly on web workers.

### Scenario D — Password Reset Collides With Rehash

Login reads the old verifier and begins hashing with new `m`. Simultaneously, the user completes a password reset.

**Analysis:** CAS on credential version and old hash must cause the stale rehash write to fail. Never retry with an unconditional UPDATE or assume a successful rehash means the user changed their password.

### Scenario E — Configuration Rollback Needed Due to High p99

The team reduces creation `m` from 128 back to 64 MiB, yet accounts updated during canary still require 128 MiB to log in.

**Analysis:** create policy and already-issued verifiers are two separate layers. Maintain verification capability for existing new hashes; evaluate capacity and, if necessary, use an authenticated rehash path—never edit PHC strings.

### Scenario F — Plaintext Password Exposed

A user's password appears in breach data. The system merely bumps Argon2id memory cost from 19 to 64 MiB and clears the alert flag.

**Analysis:** insufficient remediation. The password remains a known secret; require the user to set a **different** password, enforce appropriate step-up/recovery, and revoke at-risk sessions. Rehashing only protects the verifier against offline attacks.

### Scenario G — Legacy Hash Has Very High Cost on Smaller New Machines

Some accounts have `m=256 MiB` from an earlier deployment, while current policy creates hashes at 64 MiB.

**Analysis:** a legacy verifier is not "corrupt" merely because its cost exceeds current policy. However, if nodes lack RAM to verify it, route to an adequately sized pool or follow policy-driven recovery; never edit `m` down in the string to fit limits.

### Scenario H — Migrating Both Normalization and Memory Cost

Old verifiers used raw UTF-8 with Vietnamese diacritics; new policy uses NFC and higher memory cost. A user enters the same password using a different IME.

**Analysis:** verify under the old input policy first; only after MATCH create the new verifier under NFC/new `m`, updating both hash and policy via CAS. Do not mistake byte-encoding bugs for memory parameter errors.

### Scenario I — Mixed System With Bcrypt and PBKDF2

A team wants to "add RAM to all password hashes" by adding a `memory_cost=65536` column to the legacy credential table.

**Analysis:** bcrypt/PBKDF2 lack an equivalent memory knob; a new column does not make the algorithm memory-hard. Choose a migration strategy to Argon2id/scrypt for eligible records, or raise legacy cost within its own constraints.

### Scenario J — Deferred Rehash Under High Load

The application verifies the password matches, notices the KDF queue exceeds threshold, and skips rehashing to the higher memory cost for that request.

**Analysis:** acceptable under policy if the old verifier is still permitted and no password-compromise event requires changing the secret. Record a deferred metric; do not claim the upgrade succeeded, and never queue the password for later.

### Scenario K — Nonexistent Accounts Heat Up KDF

To resist enumeration, every nonexistent email triggers a dummy Argon2id at the new 256 MiB `m`. Bots send thousands of random emails.

**Analysis:** timing hardening widened the DoS surface. Pre-KDF limits, worker budgets, sensible dummy models, and real latency testing are needed; never run an unbounded heavy dummy computation.

### Scenario L — Parser Skips Tampered Cost

A verifier with `m=999999999` is passed straight into Argon2 without preflight.

**Analysis:** fail closed, block before KDF, alert on anomaly, and audit DB write privileges. Never "temporarily verify with a lower `m`" or skip hashing.

## 23. Design and Testing Checklist

| Question | Indicator of readiness |
| --- | --- |
| Have Argon2id `m,t,p` been distinguished? | Understand `m` in KiB, `t` passes, `p` lanes |
| Are offline guessing goals separated from online protection? | Do not treat memory cost as a substitute for rate limit/MFA |
| Has the new config been benchmarked on production-like infra? | Have p95/p99, RSS, throughput, concurrent KDF figures |
| Is RAM budgeted for peak concurrency and headroom? | Stay within pod/cgroup limits with worker caps |
| Are new-hash policy and legacy verify allowlist separate? | Legacy verifiers still verify; new hashes follow new policy |
| Are format/`m,t,p` validated before verify? | Tampered costs cannot cause OOM |
| Was verify compatibility rolled out before enabling new hashes? | All nodes can read new-cost PHCs |
| Does rehash occur only after valid verification? | Never rehash from old hash or wrong passwords |
| Do new verifiers use fresh salts and accurate metadata? | PHC stores current cost/salt/hash |
| Is CAS enforced on credential version and old verifier? | Concurrent password change/reset cannot be overwritten |
| Is `password_changed_at` preserved during lazy rehash? | Storage upgrade does not masquerade as secret rotation |
| Are forced-change/recovery flags preserved on rehash? | Rehash does not clear security state |
| Are UTF-8/NFC/legacy input policies managed? | Verify with old policy, rehash with new policy after MATCH |
| Are long-dormant accounts handled? | Long-tail policy without arbitrary mass resets |
| Is there a rollback strategy after high-`m` verifiers exist? | Sufficient capacity remains to verify issued hashes |
| Is rehash storm load mitigated? | Rehash quota, bounded KDF pool, no plaintext persistence |
| Is scrypt memory modeled by `N,r`? | Do not confuse scrypt `N` with Argon2 `m` |
| Are bcrypt/PBKDF2 recognized as lacking a memory knob? | Adapters/migrations have dedicated policies |
| Does migration telemetry avoid logging verifiers? | Aggregated policy/param metrics respecting account privacy |
| Tested across canary and multiple nodes? | No node-dependent verification failures |

### Suggested Test Suite

```text
01. New hash uses current m/t/p                      -> PHC records policy accurately.
02. Same password hashed twice                       -> different salts and PHCs.
03. Old verifier low m, right password               -> verify MATCH using stored params.
04. Old verifier low m, wrong password               -> MISMATCH; no rehash.
05. Right password, upgrade needed                   -> new hash created with fresh salt/new m.
06. New hash already matches policy                  -> no redundant rehash.
07. Create policy config changed                     -> existing DB verifiers unchanged.
08. Tampered huge m in PHC                           -> COST_REJECTED before KDF.
09. Malformed/unknown PHC version                    -> fail closed, distinct telemetry.
10. Current m PHC during canary                      -> all nodes verify successfully.
11. Old node lacks support for new m                 -> cluster-wide hash_new stays off.
12. 20+ concurrent KDFs, raised m                    -> bounded workers, no OOM.
13. Rehash storm at login peak                       -> quota/defer emits metrics.
14. Lazy rehash vs password reset race               -> CAS does not overwrite new password.
15. CAS fails, server retries                        -> never drops WHERE conditions.
16. Lazy rehash                                      -> password_changed_at unchanged.
17. Password-change-required flag                    -> rehash does not clear it.
18. Leaked plaintext password                        -> rehash does not clear warning.
19. Legacy raw Unicode account                       -> verify raw before NFC rehash.
20. New NFC account                                  -> composed/decomposed verify equivalently.
21. New scrypt N/r/p cost                            -> measure RAM, save params, fresh salt.
22. Legacy bcrypt/PBKDF2                             -> right algorithm adapter, no fake m.
23. Rollback create policy                           -> still verifies issued high-m hashes.
24. Dummy verifier / nonexistent account             -> pre-KDF limiter, no DoS.
25. Corrupt data in parser                           -> never edits salt/m/algorithm.
26. KDF worker/Redis limiter failure                 -> controlled fail-closed/degraded policy.
27. DB rehash commit error                           -> never reports upgrade complete.
28. Session issuance after concurrent password change-> checks auth epoch/state.
29. Metrics/logs/tracing                             -> no passwords or full verifiers.
30. Multi-tenant peak and canary rollout             -> p99/RAM within approved SLO.
```

## 24. Takeaways

- **Changing memory cost updates the policy for creating new password verifiers**, without automatically altering stored hashes; old Argon2id verifiers keep their historical `m,t,p`.
- For **Argon2id**, `memory_cost` is in **KiB**: `65536 KiB = 64 MiB`. `t`, `p`, and overhead affect time/CPU/RAM, requiring full-configuration benchmarking.
- **Memory cost defends against offline guessing**, while rate limits, bounded KDF workers, MFA, and session management protect the online flow. Neither layer replaces the other.
- **Rehash only after valid verification**, generate a fresh salt, use current cost, and apply **CAS** so concurrent password changes or resets are never overwritten. Lazy rehashing is not an actual password change.
- **Read first, write second on rollout:** every node must verify hashes at the new cost before any node issues verifiers at that cost. Rolling back creation policy **does not reduce the RAM needed to verify already-issued hashes**.
- **Do not allocate RAM beyond infrastructure limits:** measure p95/p99, peak RSS, CPU, concurrency, rehash storms, admission, and load-shedding effectiveness in production-like environments.
- **Do not edit old PHCs or rehash stored hashes** to raise `m`; a new salt/cost only makes sense when computing a fresh verifier from a **verified candidate password**.
- **Scrypt uses the `N,r,p` model**; bcrypt and PBKDF2 **have no equivalent memory knob**. Algorithm migration requires proper adapters, input/Unicode policies, and a controlled transition plan.
- If a **password has been leaked in plaintext**, increasing memory cost does not make the old secret safe again: enforce a password change, proper authentication, and handle at-risk sessions/tokens.

### References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 variants, memory/time/parallelism parameters, and memory-hardness.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing configurations, work factors, hash upgrades, salts, and peppers.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `memory_cost` in KiB, `time_cost`, `parallelism`, `hash()`, `verify()`, and `check_needs_rehash()`.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifiers, changing compromised secrets, guessing protections, and authenticator lifecycle.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): `N,r,p`, memory-hardness, and scrypt properties.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, iteration count, salt, and key derivation components.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, reauthentication, MFA, and preventing account enumeration.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): password reset and controlled single-use tokens.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): `scrypt()` and `pbkdf2_hmac()` APIs when integrating legacy verifiers.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): NFC/normalization to preserve multilingual password verification.
