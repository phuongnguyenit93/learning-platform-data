# scrypt Deployment Limits: Resources, Parameters, and Login Flow Protection

## 1. Why Does scrypt Have Distinct Deployment Limits?

Within the **scrypt** chapter, the lesson **“scrypt Deployment Limits”** goes beyond explaining the algorithm to ask a practical question: **How much CPU, RAM, and time can your server dedicate to each password creation or verification without losing availability?**

scrypt is a **memory-hard** *password-based key derivation function* (KDF). By requiring substantial memory and tunable computational work, scrypt raises the cost of offline guessing against a leaked password hash database. In return, every legitimate login request also consumes authentication server resources.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, learners must master safe password storage and verification, distinguish password hashing from general encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, and apply salts, cost tuning, hash upgrades, and login protections. **scrypt's deployment limits** directly impact all of those requirements.

After this lesson, you will be able to:

- Explain `N`, `r`, `p` and their validity rules accurately.
- Estimate core memory and distinguish it from **actual peak memory** and library `maxmem`.
- Budget concurrency across multiple verifications within VMs/containers and worker pools.
- Design parameter validation before running the KDF to prevent allocation failures and DoS risks.
- Generate salts, store algorithm/parameters/digest, verify safely, and plan hash upgrades.
- Benchmark and compare scrypt against Argon2id, bcrypt, and PBKDF2 on real hardware.

## 2. scrypt's Role in the Threat Model

### 2.1. When Password Hashes Are Stolen

If an attacker acquires a DB dump containing hashes, salts, and parameters, they can test candidate passwords **offline**, bypassing the login endpoint entirely. CAPTCHA, rate limiting, and server-side lockout policies do not directly constrain their computation rate.

If an app stores `SHA256(password)` or `SHA256(salt || password)`, each guess can be quite cheap. Per-record salts defeat precomputed lookup tables, yet **do not turn SHA-256 into a slow KDF**.

scrypt demands much more CPU and memory per guess. That is the security purpose of memory hardness: making parallelized testing of vast candidate lists resource-intensive.

```mermaid
flowchart LR
    A["User password"]
    B["Unique random salt"]
    C["scrypt(N, r, p)"]
    D["Store scheme + params + salt + digest"]
    E["Leaked hash DB"]
    F["Attacker tests candidates offline"]
    G["Each guess consumes CPU and RAM"]
    A --> C
    B --> C
    C --> D --> E --> F --> G
```

**Do not misunderstand:** scrypt does not increase the entropy of a user-chosen password. Very common passwords can still be guessed in few attempts. Passwords exposed via phishing or reuse can be exploited in credential stuffing; combine scrypt with MFA/passkeys, password policies, and session protections.

### 2.2. When Attackers Target the Login Interface

In an online attack, the server itself runs scrypt on every password check. If a bot floods requests, server CPU and memory can be exhausted even when every password is wrong. Consequently, **the cost designed to defeat offline guessing becomes an online DoS surface** if left unguarded.

| Context | How scrypt Helps | What Else Is Required |
|---|---|---|
| Offline hash cracking | Raises per-guess cost, especially RAM | Unique salts, unpredictable passwords, DB/backup protection |
| Online password guessing | Still verifies correct passwords | Rate limiting, KDF budgets, anti-bot controls |
| Credential stuffing | Cannot tell who legitimately knows the password | MFA/passkeys, anomalous login detection |
| Corrupt hashes or metadata | Does not self-defend against huge parameters | Parser and parameter allowlist before execution |
| Hash upgrades | Can verify legacy records with stored parameters | Self-describing metadata and safe rehashing path |

## 3. The Three Parameters N, r, p

In scrypt, the three main cost parameters are denoted **`N`, `r`, and `p`**. In Python's `hashlib.scrypt`, parameter names are lowercase: `n`, `r`, `p`.

| Parameter | Meaning | When Increased | Limits to Watch |
|---|---|---|---|
| `N` | CPU/memory cost, scale of ROMix work | Memory and computation grow roughly proportionally across many configs | Must be a power of 2 greater than 1; libraries enforce upper bounds |
| `r` | Block size | Increases block size, memory, and work | Must be positive and not overflow size calculations |
| `p` | Parallelization parameter, number of work chunks | Increases total work; peak RAM growth depends on implementation | Must be positive; not the number of concurrent login requests |

In typical implementations, the core memory component is approximated by:

```text
M_core ≈ 128 × N × r (bytes)
```

Total work can be roughly thought of as scaling with `N × r × p`, though this expression cannot replace benchmarking or predict exact latency on specific hardware.

### 3.1. Core Memory Calculation Examples

Assuming `r=8`:

| N | Approximate M_core | Interpretation |
|---:|---:|---|
| 2¹⁴ = 16,384 | 16 MiB | Illustrative configuration |
| 2¹⁵ = 32,768 | 32 MiB | Doubling N roughly doubles core memory |
| 2¹⁶ = 65,536 | 64 MiB | Can create RAM pressure under many concurrent verifications |
| 2¹⁷ = 131,072 | 128 MiB | Must evaluate concurrency and container limits carefully |

**This table is not a list of recommended security baselines.** Minimum parameter guidance evolves over time; verify current organizational policies and standards before deployment.

### 3.2. Core Memory Is Not Peak RSS

A scrypt evaluation also allocates buffers, runtime structures, backing library data, stack frames, and auxiliary resources. An implementation can allocate more than `128 × N × r`; how `p` and parallel execution are implemented also shifts peak memory.

Therefore, **32 MiB of core memory does not mean a scrypt call uses exactly 32 MiB RSS**, and you must never size container memory limits by multiplying theoretical numbers while ignoring overhead.

### 3.3. p Is Not Server Concurrency

Setting `p=2` specifies parallelization within **a single scrypt call**, not that the server is capped at two concurrent verifications. The number of concurrent KDF tasks allowed on a server must be governed by **worker pools, semaphores, and CPU/RAM budgets**.

You cannot take bcrypt's `cost=12`, Argon2id's `time_cost=3`, or PBKDF2's iteration counts and compare them directly against scrypt's `N`, `r`, `p`.

## 4. Limits from Algorithm, API, and OpenSSL

A scrypt implementation can fail even when the function is called syntactically correctly. Common causes include:

1. Invalid `N` (not a power of 2 or too small).
2. Non-positive `r` or `p`, or a parameter combination unsupported by the implementation.
3. Memory size or work counter calculations overflowing numeric/architecture bounds.
4. Parameters demanding more memory than the library's permitted ceiling.
5. Insufficient host/container RAM for allocation.
6. Execution exceeding timeouts, CPU quotas, or saturating queues.
7. Different runtime/OpenSSL versions having different default ceilings and error handling.

### 4.1. `maxmem` in `hashlib.scrypt`

In Python, `hashlib.scrypt` accepts `maxmem` — a memory ceiling enforced on the **scrypt operation at the library/OpenSSL layer**. If parameters demand more than the library allows, the call may fail with an error.

```python
import hashlib

derived = hashlib.scrypt(
    b"mat-khau-gia-lap",
    salt=b"random-salt-demo",  # Illustrative API call only; never use static salts in production
    n=2**14, r=8, p=1,
    dklen=32,
    maxmem=64 * 1024 * 1024,
)
```

This is an **API invocation example**, not a complete hash storage design and not a production threshold. `maxmem` must fit the chosen profile and be tested on the exact target Python/OpenSSL build.

**`maxmem` is not equivalent to a container memory limit.** Nor does it cap the total number of active scrypt calls. If each call is permitted tens of MiBs and dozens run at once, the pod can still OOM.

### 4.2. Never Fix Errors by Raising `maxmem` Unboundedly

If you encounter a “memory limit exceeded” error, investigate:

- Do `N,r,p` match an approved profile?
- Does `maxmem` match the profile's memory requirement?
- Does the runtime/OpenSSL version impose stricter defaults than your dev machine?
- Are cgroup memory, physical RAM, and concurrent KDF counts within budget?
- Did a request or corrupted hash supply abnormally huge parameters?

Blindly raising `maxmem` can convert an early caught error into an **OOM kill** or whole-service stall.

### 4.3. Never Let Clients Control N/r/p

KDF parameters must come from **authentication policy** or validated hash metadata checked by a strict parser. Never read them directly from login query parameters or request bodies. Corrupt or tampered DB records must likewise be blocked before calling the KDF.

Maintain an **allowlist of accepted profiles** for both current and legacy hashes, cap salt/digest sizes, bound costs to available resources, and translate technical failures into safe responses.

## 5. RAM/CPU Budgeting for Concurrent Verifications

A pod/container has its own memory limit, often much smaller than physical host RAM. Native scrypt allocations may also be absent from managed heap metrics.

Let:

- `L`: actual instance/container memory limit (MiB).
- `B`: baseline application memory under load (MiB).
- `R`: headroom for spikes, GC, buffers, and co-located tooling (MiB).
- `M`: **measured peak incremental memory** of one scrypt call (MiB).
- `C`: number of **actually concurrent** scrypt executions.

RAM-based planning upper bound:

```text
C_mem ≤ floor((L − B − R) / M)
```

If `L ≤ B+R`, there is zero RAM headroom for new tasks. This is only a **RAM bound**; CPU and memory bandwidth may saturate earlier.

### Example: A 2 GiB Pod

Assumptions:

| Component | Assumed Value |
|---|---:|
| Container limit L | 2,048 MiB |
| Baseline memory B | 600 MiB |
| Headroom R | 400 MiB |
| Incremental peak M per call | 40 MiB |
| RAM left for KDF | 1,048 MiB |

This yields `floor(1048/40) = 26` concurrent calls under the RAM bound. **Do not immediately set the limit to 26**: the pod may have only a few vCPUs or hit memory-bandwidth saturation much sooner. Test increasing concurrency on real hardware while monitoring RSS/cgroup peak, CPU throttling, p95/p99 latency, and error rates.

If a pod runs **4 worker processes**, and each process sets a semaphore of **8 slots**, effective pod concurrency can hit **32 calls**, not 8. Coordinate limits across the entire scope sharing the memory limit.

### New Hashes and Rehashes Also Consume Budget

Registration, password change, password reset, and hash upgrade paths all invoke the KDF. When a login verifies a legacy hash and then rehashes at a new cost, total CPU and latency rise noticeably. Do not throttle only `/login` while leaving other hash-creating endpoints unprotected.

## 6. Protecting the Login Flow Against DoS

```mermaid
flowchart TD
    A["Login request"]
    B["Input limits, bot checks, and rate limiting"]
    C{"Admitted?"}
    D["Safe rejection / challenge"]
    E["Acquire KDF permit"]
    F{"Permit or queue slot available?"}
    G["Backpressure / load shedding"]
    H["Read credential + validate profile"]
    I["Verify with scrypt"]
    J["MFA, session policy, risk checks"]
    K["Response"]
    A --> B --> C
    C -- "No" --> D
    C -- "Yes" --> E --> F
    F -- "No" --> G
    F -- "Yes" --> H --> I --> J --> K
```

Combine three defensive layers:

1. **Early admission checks:** bound request body and password lengths sensibly, enforce per-account/source and global rate limits, and filter suspicious traffic prior to calling the KDF.
2. **Bound active KDF execution:** use semaphores or worker pools sized to CPU/RAM and shared process counts within the container.
3. **Bounded queues:** enforce timeouts, backpressure, and retry behavior that does not amplify load during congestion.

A subtle bug: an HTTP request is cancelled by the client, causing application code to **release its permit**, while the native thread computing scrypt is still running. If new tasks are admitted, active KDFs exceed the quota. **Release permits only when the KDF work has genuinely finished or been reliably halted.**

### Handling Nonexistent Accounts

If the system skips KDF execution for nonexistent user IDs, response times can inadvertently leak account existence. Some designs run a **dummy hash** at equivalent cost to narrow timing differences, yet those evaluations must still be accounted for in RAM/CPU budgets and anti-abuse limits.

Never return messages leaking account existence, passwords, or hash parameters. Verification failures, format errors, and memory errors must be tracked separately in internal telemetry without granting sessions improperly.

## 7. Salt and Storage Format for scrypt

scrypt is a KDF returning a **derived byte sequence**. Low-level APIs like `hashlib.scrypt` do not automatically serialize algorithm, salt, and parameters into a universally portable password-hash string.

Therefore, each stored record needs at minimum:

```text
scheme      = scrypt
version     = 1  (application format version)
N, r, p     = parameters used
salt        = unique random bytes, encoded for storage
derived_key = output bytes, encoded for storage
```

**Salt** is freshly generated by a CSPRNG for **each hash**; it can be stored alongside the digest and need not be secret. **Pepper** (if used) is an external secret key outside the DB with separate management/rotation requirements, not a replacement for salt. A hash is not an encrypted password that can be decrypted.

Avoid inconsistent auto-trimming, lowercasing, Unicode mutation, or truncation of passwords. Bound input lengths against DoS while staying compatible with passphrases and your chosen API.

### Verifying Legacy Hashes Requires Trusted Metadata

Do not apply a single current `N/r/p` configuration to verify **every previously stored hash**. Select the matching profile from the legacy record after validating schema and resource bounds. If metadata is insufficient to reproduce the legacy KDF call, use a secure password-reset flow.

## 8. Hands-On Python: Generating Salts, Storing, and Verifying

This snippet uses `hashlib.scrypt`, `secrets`, `hmac.compare_digest`, and an illustrative JSON schema. Its goal is to demonstrate **how to serialize records and constrain parameters before calling the KDF**. In production, prefer a vetted password-hashing layer or framework rather than inventing a custom storage format unnecessarily.

```python
import base64
import binascii
import hashlib
import hmac
import json
import secrets

# API illustration only; do not treat parameters as production policy.
PROFILE = (2**14, 8, 1)
MAXMEM = 64 * 1024 * 1024
SALT_BYTES = 16
DK_BYTES = 32
MAX_INPUT_BYTES = 2048

def utf8_password(password: str) -> bytes:
    raw = password.encode("utf-8")
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Input too long")
    return raw

def derive(password: str, salt: bytes) -> bytes:
    n, r, p = PROFILE
    return hashlib.scrypt(
        utf8_password(password),
        salt=salt,
        n=n, r=r, p=p,
        dklen=DK_BYTES,
        maxmem=MAXMEM,
    )

def make_record(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    dk = derive(password, salt)
    n, r, p = PROFILE
    record = {
        "scheme": "scrypt", "version": 1,
        "n": n, "r": r, "p": p,
        "salt": base64.b64encode(salt).decode("ascii"),
        "dk": base64.b64encode(dk).decode("ascii"),
    }
    return json.dumps(record, separators=(",", ":"))

def decode_field(obj: dict, field: str, size: int) -> bytes:
    value = obj[field]
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Invalid hash field")
    raw = base64.b64decode(value, validate=True)
    if len(raw) != size:
        raise ValueError("Invalid length")
    return raw

def verify_record(password: str, stored: str) -> bool:
    try:
        if not isinstance(stored, str) or len(stored) > 512:
            return False
        obj = json.loads(stored)
        if not isinstance(obj, dict):
            return False
        if obj.get("scheme") != "scrypt" or obj.get("version") != 1:
            return False
        n, r, p = PROFILE
        # Allowlist policy: never read arbitrary cost from metadata.
        if (obj.get("n"), obj.get("r"), obj.get("p")) != (n, r, p):
            return False
        salt = decode_field(obj, "salt", SALT_BYTES)
        expected = decode_field(obj, "dk", DK_BYTES)
        actual = derive(password, salt)
        return hmac.compare_digest(expected, actual)
    except (KeyError, ValueError, TypeError, OverflowError, binascii.Error):
        # Technical errors should be categorized internally; do not grant session.
        return False

stored = make_record("mat-khau-vi-du-khong-dung-thuc-te")
assert verify_record("mat-khau-vi-du-khong-dung-thuc-te", stored)
assert not verify_record("sai", stored)
```

**Limitations of this example:**

- `PROFILE` is hardcoded for clarity; systems with legacy hashes need a controlled **profile allowlist** without dropping validation.
- `MAXMEM` caps only a single call at the library/OpenSSL layer; it does not replace semaphores, container limits, or rate limiting.
- `compare_digest` compares digests safely, yet **does not make total login timing uniform** because DB lookups, parsing, KDF calls, and branches still vary.
- The snippet omits DB transactions, MFA, login attempt tracking, sessions, migrations, secret management, and bot defenses. Abnormal resource exhaustion must be safely observed rather than treated solely as a wrong password.
- Python password strings are not guaranteed to be zeroed from RAM immediately; avoid retaining them long or writing them to logs/queues.
- Example parameters are **not recommended minimum thresholds**; choose settings from policy, current guidance, and benchmarks.

## 9. Measuring Performance in Production-Like Environments

Fast execution on a laptop is no basis for sizing Kubernetes pods, small VMs, or shared hosts. Account for **CPU quotas, RAM limits, library/OpenSSL versions, process counts, DB latency, and user load**.

| Metric | Measurement Goal |
|---|---|
| KDF hash/verify p50, p95, p99 | Latency at low load and under concurrent verifications |
| RSS / cgroup current and peak memory | True memory usage, including native allocations outside managed heaps |
| CPU utilization, throttling | Detect CPU bottlenecks caused by N/r/p or concurrency |
| Active workers, queue depth, wait time | Validate queuing and execution bounds |
| Admission rejection rate | Observe behavior when KDF budgets are saturated |
| OOMs, memory allocation errors, timeouts | Catch unsustainable configurations |
| Rehash rate | Measure combined cost of legacy verification + new hashing |
| End-to-end login p95/p99 | Verify SLOs including DB, MFA, and session creation |

Load tests should ramp concurrency in authorized environments, covering wrong passwords, nonexistent accounts, dummy hashes, resets, and rehashing, as well as node loss and client timeouts. Record **parameters, library versions, hardware, limits, and results** so you can re-evaluate whenever the environment changes.

Never respond to a bot attack by dropping `N` or `r` to very low values just to “run faster.” Prioritize abuse filtering, resource caps, backpressure, and capacity scaling based on metrics; any reduction in security strength requires formal security review.

## 10. Upgrading N/r/p and Migrating Algorithms

### 10.1. Rehashing After Successful Verification

Changing cost policy does not automatically update existing hashes. Standard workflow:

1. Read legacy hash and metadata; validate the legacy profile against an allowlist.
2. Verify **the submitted password** using the previously stored cost and salt.
3. Complete additional policy checks.
4. If an upgrade is needed, use **the submitted password** to compute a new hash with current cost and a fresh salt.
5. Perform a **conditional** DB update so concurrent password changes are never overwritten.
6. Monitor rehash rates, CPU/RAM peaks, and compatibility errors.

Never “re-hash an old digest” and claim equivalence to hashing the real password; never swap the salt in an old record while keeping the digest. For dormant accounts or dangerously weak hashes, rely on a **secure password reset flow**.

### 10.2. Canary and Rollback Compatibility

If a newer application version creates hashes under a new profile, any older version rolled back to must still be able to **verify those new records**. Rolling back hash-creation policy does not revert already-created hashes to the old profile. Ensure all running instances support verifying every active scheme before rolling out.

### 10.3. Choosing scrypt or Another Algorithm?

| Algorithm | Characteristics | Selection Notes |
|---|---|---|
| **scrypt** | Memory-hard, N/r/p | Suitable when infrastructure and libraries support it; requires RAM/CPU and version management |
| **Argon2id** | Memory-hard, memory/time/parallelism | Usually preferred for new systems when feasible; benchmark RAM and CPU |
| **bcrypt** | Cost mainly scales CPU | Common in legacy systems; many implementations cap passwords at **72 bytes** |
| **PBKDF2** | HMAC iterations, primarily CPU | Useful for specific compatibility/certification mandates; lacks equivalent memory hardness |

Never assume two algorithms offer equal resistance against attacker hardware simply because server verification times match. Attacker hardware and memory characteristics differ.

## 11. Applied Scenario: scrypt Pod OOM

Consider a login pod with the following assumptions:

- Container limit **1,536 MiB**.
- Baseline **500 MiB**, headroom **300 MiB**.
- Each scrypt call has roughly **64 MiB** core memory, yet measured peak increment is **76 MiB**.
- **4 worker processes**, each permitting **5 concurrent verifications**.

Calculation:

```text
RAM left for KDF = 1536 − 500 − 300 = 736 MiB
Memory bound ≈ floor(736 / 76) = 9 calls / pod
Current configuration = 4 × 5 = 20 calls / pod
Incremental KDF peak ≈ 20 × 76 = 1520 MiB
```

The current configuration can easily exceed the container limit under concurrent traffic. **Even setting `maxmem` per call fails to control the aggregate number of simultaneous executions.**

Remediation: confirm peak allocations in cgroup metrics, coordinate permits pod-wide, test concurrency caps below the bound of 9, add bounded queues and backpressure, filter bots before KDF execution, test node-loss failover, and scale capacity if needed. Never switch to plain SHA-256 to avoid OOMs.

### Analysis Questions

- If you looked only at 64 MiB core memory and ignored the 76 MiB peak, in which direction would your concurrency estimate err?
- If all active requests are cancelled by clients, what must hold the permit until scrypt truly exits?
- When changing N/r/p while many accounts hold legacy hashes, which profiles must stay supported?
- How can a system shed load without leaking account existence?

## 12. Common Deployment Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Treating scrypt as secure even at overly low cost | Offline guessing becomes cheap | Check current recommendations and benchmark |
| Letting requests supply N/r/p | Can trigger unexpected RAM/CPU spikes | Enforce profile allowlists and schema validation |
| Treating `p` as concurrent login count | Misallocates resource budgets | Distinguish algorithm parameters from worker pools |
| Equating `M_core` with peak RSS | Omits buffers and overhead | Measure peak on real runtimes and containers |
| Relying solely on `maxmem` | Concurrent calls still stack into OOM | Enforce memory-scoped semaphores and bounded queues |
| Ignoring client timeouts | Permits may be freed while native KDF keeps running | Tie permit lifetime to actual task completion |
| Storing digests without salt/params | Breaks verification and hash migration | Store scheme, version, N/r/p, salt, and digest |
| Skipping hash metadata validation | Malicious costs or malformed records cause DoS | Parse safely with length and cost caps |
| Treating salt as a secret | Confuses salt with pepper | Keep salts unique and public; store optional pepper separately |
| Using SHA-256 to “save RAM” | Loses offline guessing protection | Keep a password KDF and solve capacity properly |
| Rehashing legacy digests directly | Not an equivalent security upgrade | Rehash from a verified plaintext password |
| Assuming scrypt replaces MFA | Compromised passwords still grant login | Pair with MFA/passkeys and login controls |

## 13. Acceptance Checklist

- [ ] scrypt is used as a **password KDF**, never plain SHA-256 or reversible encryption for password storage.
- [ ] N/r/p are valid, stored with scheme/version, and restricted to an approved profile allowlist.
- [ ] A fresh salt is generated via CSPRNG per hash, stored with complete metadata and digest.
- [ ] Input/record sizes, byte encodings, and hash formats are validated before calling the KDF.
- [ ] `maxmem` is set deliberately and tested on the exact OpenSSL/runtime version.
- [ ] RSS/cgroup peak, CPU, p95/p99 latency, and concurrency are measured on production-equivalent hardware.
- [ ] Concurrent verifies/hashes/rehashes are bounded per pod/instance, not merely per process.
- [ ] Admission control, rate limiting, bounded queues, and backpressure are enforced.
- [ ] Request cancellation does not release KDF permits while native execution continues.
- [ ] Legacy profiles are supported under strict bounds; post-login rehashing uses fresh salts and conditional updates.
- [ ] MFA/passkeys and account recovery flows are protected appropriately.
- [ ] Passwords, OTPs, session tokens, and full hash strings are never logged.
- [ ] Canary/rollback compatibility and periodic cost reviews after hardware/library upgrades are planned.

## 14. Self-Check Questions

1. Why is scrypt classified as memory-hard, and what does that mean against offline password cracking?
2. With `N=2^15`, `r=8`, roughly how many MiB is scrypt's core memory?
3. Does `p=2` mean the server can run at most two concurrent verifications?
4. Why can't you size a container's memory limit strictly at `128 × N × r`?
5. Does `maxmem` in `hashlib.scrypt` replace container memory limits and semaphores?
6. Why must database-sourced parameters be validated before calling the KDF?
7. In a pod with four workers each capping verifications at 8, what is the pod-wide concurrency ceiling?
8. Why can HTTP request timeouts cause KDF slot overruns if cancellation is mishandled?
9. When raising N/r/p, how must legacy hashes be verified and updated?
10. In what situations might Argon2id, bcrypt, or PBKDF2 fit better than scrypt?
11. Why doesn't raising hash cost after a database leak protect an already-stolen dump?
12. Which metrics help distinguish CPU bottlenecks, RAM saturation, and queuing delays?

**Remember:** scrypt deployment limits sit at **the intersection of offline guessing resistance and authentication server operability**. Choose evaluated parameters, generate unique salts, store complete metadata, bound memory per call and **total concurrent KDF executions**, filter abuse prior to verification, and plan hash upgrades systematically — no single `N` value guarantees safety across all hardware.