# Password KDFs Must Be Resource-Intensive

**Chapter:** Hash Functions and KDFs  
**Topic:** Password KDFs Must Be Resource-Intensive  
**Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, cost parameters, hash upgrades, and login-flow protection.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a **password KDF** is designed to **consume controlled resources**, unlike general-purpose cryptographic hashes optimized for speed.
2. Analyze the impact of **processing time, CPU, memory, and parallelism** on password-guessing cost when a database is exposed.
3. Compare the resource characteristics of **Argon2id, scrypt, bcrypt, and PBKDF2** without equating their parameters directly.
4. Establish a process to benchmark, select, and monitor **work factors** on real hardware, accounting for concurrent verifications and denial-of-service risk.
5. Implement password storage with **salts**, verification via library APIs, and **hash upgrades** when legacy parameters become outdated.

## 1. Why Must Password Hashing Intentionally Consume Resources?

Most cryptographic hash functions such as SHA-256 are designed to compute quickly across diverse data. That is beneficial when verifying file integrity or generating data fingerprints. When storing passwords, however, **high speed becomes a liability** if the hash database is copied.

Suppose a record contains:

```text
username  = minh
algorithm = <password-KDF>
parameters= <cost-settings>
salt      = <random-per-password-salt>
hash      = <derived-verifier>
```

An attacker holding this table generally does not need to call the login API. They pick a candidate password, run the exact algorithm with the record's salt and parameters, and compare results. This testing runs **offline** and can scale across many CPUs, GPUs, or specialized hardware.

A sound password KDF forces both the legitimate server **and** the attacker to pay a substantial cost for **each candidate**. The server usually verifies only a few times per login session; an attacker wants to test millions or billions of candidates. This asymmetry is what a password KDF exploits.

| Property | General Cryptographic Hash (e.g., SHA-256) | Password KDF (e.g., Argon2id) |
| --- | --- | --- |
| Design goal | Compute data digests efficiently | Make testing many candidate passwords expensive |
| Cost parameters | No equivalent work-factor mechanism | Tunable time, memory, or iteration cost |
| Unique per-password salt | Not built into general-purpose hash calls | Supported or required by libraries/password-hash formats |
| Offline guessing resistance | Direct SHA-256 is far too fast for this goal | Raises the cost of **each** trial, depending on algorithm and parameters |
| Verification | Hand-rolled comparisons are error-prone | Use the library's dedicated verify API |

**Password hashing differs from general encryption:** encryption allows recovering data when holding the decryption key; a password KDF creates a one-way verifier to check candidate passwords without any decryption operation to recover the original password. Password KDFs also differ from KDFs that derive keys from **high-entropy secrets**, such as HKDF: never substitute HKDF or SHA-256 directly for password hashing.

## 2. The Threat Model Determines the Meaning of Cost

Before selecting an algorithm, separate two scenarios:

### Online Guessing

An attacker sends requests to the login endpoint, tries candidate passwords, and observes responses. Guessing speed is governed by network latency, rate-limiting policies, server resources, MFA/passkeys, and anomaly detection.

A resource-intensive KDF reduces how many verifications fit in one second, **yet is not sufficient** to protect an online endpoint on its own. If every spoofed request immediately triggers heavy CPU/RAM usage on the server, an overly heavy KDF can expose the system to denial of service.

### Offline Guessing

An attacker already possesses the hash and salt table and tests candidates locally on their own infrastructure. Rate limiting, CAPTCHAs, and wait delays at the login endpoint **cannot restrict** these attempts.

A password KDF, unique random salts per record, hard-to-guess passwords, and data/secret protection are critical defenses when a DB leaks.

```mermaid
flowchart TD
    A["Attacker wants to guess passwords"] --> B{"Already has hash + salt dump?"}
    B -->|No| C["Guess online via login endpoint"]
    B -->|Yes| D["Test candidates offline on own hardware"]
    C --> E["Rate limiting, automation detection, MFA/passkeys"]
    D --> F["Appropriately costed password KDF + strong passwords"]
    E --> G["Reduce account takeover likelihood"]
    F --> G
```

**Do not conflate them:** increasing verification time on the server makes each request costlier, yet offline defense effectiveness also depends on algorithm architecture and the attacker's hardware optimization capabilities. You cannot extrapolate an adversary's exact GPU speed from a single CPU measurement on your server.

## 3. Types of Cost in a Password KDF

### 3.1. Time and CPU Cost

A **work factor** increases the number of computational steps required per hash/verify. For example, PBKDF2 increases iteration count; bcrypt uses a logarithmic cost; Argon2id takes a parameter for passes over memory.

In general, raising cost increases verification latency on the server. However, the scaling relationship is not always linear across devices, and parameter values from different algorithms cannot be compared directly.

### 3.2. Memory Cost (*Memory Hardness*)

A **memory-hard** KDF forces computation to access a substantial memory region, making massively parallel trials expensive in RAM or memory bandwidth.

For example, a configuration using roughly **64 MiB per verification** needs about **2,560 MiB (2.5 GiB)** of memory for **40 concurrent runs**, before overhead and other services. This is a server capacity calculation, **not** a prediction of the RAM/GPU footprint a particular attacker must use.

Memory hardness makes parallel scaling costlier, especially where memory and bandwidth on GPUs/ASICs are constrained resources. Still, no algorithm guarantees "GPUs cannot run it" or "brute force is impossible."

### 3.3. Intra-KDF Parallelism vs. Inter-Request Concurrency

Make a sharp distinction:

- **Parallelism within one Argon2id execution:** the `parallelism` parameter (often denoted `p`) controls the number of lanes and supported internal concurrency; it does **not** mean total RAM is automatically multiplied by `p`. The memory cost parameter describes the total working memory region for one computation per the algorithm's definition.
- **Multiple concurrent verifications:** if `C` requests execute simultaneously, RAM usage scales roughly as `C × m`, plus overhead. This is the crucial multiplier when sizing server capacity.
- **Attacker-side parallelism:** candidates can be distributed across many machines. KDF parameters increase per-trial cost, but impose no global rate limit on an adversary.

### 3.4. Costs Beyond the KDF Call

An authentication endpoint must also receive requests, parse JSON, normalize Unicode per policy, query the DB, read credentials, manage sessions, and log events. A strong password KDF does not excuse omitting input size caps, timeouts, and queue limits.

## 4. Comparing Argon2id, scrypt, bcrypt, and PBKDF2 by Resource Profile

| Algorithm | Primary Cost Mechanism | Common Parameters | Practical Strengths / Limitations |
| --- | --- | --- | --- |
| **Argon2id** | Time **and memory**; memory-hard design | `memory_cost` (KiB in many APIs), `time_cost`, `parallelism` | Strong choice for new systems when trusted libraries exist; must benchmark memory under load |
| **scrypt** | CPU and memory; memory-hard design | `N` or `n`, `r`, `p` | Suitable option when Argon2id is unavailable; configuration must respect library and hardware limits |
| **bcrypt** | CPU work factor (Blowfish key setup) | `cost` / `rounds` on base-2 log scale | Mature ecosystem; not memory-hard like Argon2id/scrypt; many implementations limit **inputs to 72 bytes** |
| **PBKDF2-HMAC** | HMAC iteration count; typically parallelizable on specialized hardware | `iterations`, PRF/HMAC, salt, output length | Useful where compatibility/standards compliance is required; not memory-hard, requires high iteration counts per current guidance |

Parameters **do not convert directly**. Argon2id `time_cost=3` does not equal bcrypt `cost=3`, `p=1` in Argon2id does not mean the exact same thing as `p=1` in scrypt, and 100,000 PBKDF2 iterations cannot be compared to 100,000 "Argon2id rounds."

**Direct SHA-256 or SHA-512, even with an appended salt, is not a suitable substitute for a password KDF.** Salts and work factors solve two distinct problems; missing either degrades defense.

### Argon2id

Argon2id blends properties of Argon2 variants to suit password hashing across many scenarios. Key parameters:

- **`memory_cost` / `m`**: total working memory; for example, in `argon2-cffi`, `65536` KiB equals 64 MiB for one computation.
- **`time_cost` / `t`**: number of passes/iterations over the memory region, affecting processing duration.
- **`parallelism` / `p`**: lane count and parallelism; affects how the implementation utilizes CPU and memory, so benchmark per platform.
- **Salt/hash lengths**: control per-password random data and derived output, **cannot replace** m/t/p.

Do not look only at `t`. A large `t` with too little memory may fail to deliver the intended cost profile against parallel hardware. Conversely, a very large `m` can overload the server under heavy traffic.

### scrypt

Common parameters are `N` (work factor, usually a power of 2), `r` (block size), and `p` (parallelization parameter). A standard estimate for core working memory is **roughly `128 × N × r` bytes**, excluding overhead or implementation costs; actual consumption and runtime also depend on the library, `p`, and system behavior.

Never raise `N`/`r`/`p` by guesswork. A parameter set that succeeds on a test laptop may exceed memory and concurrency limits in deployment.

### bcrypt

With bcrypt, incrementing `cost` by one roughly doubles the core work. Still, actual throughput depends on implementation and hardware. bcrypt remains useful in legacy systems, but note **passwords longer than 72 bytes**: some library versions reject them, while older implementations silently truncate. Check the exact behavior of your library.

Never silently truncate password strings to "fit" bcrypt's limit. When migrating gradually to Argon2id, verify legacy hashes under the old algorithm and policy, then create the new hash from the **successfully verified original password**.

### PBKDF2

PBKDF2 relies on a pseudorandom function such as HMAC and scales cost via iteration count. PBKDF2 does not enforce a large working memory footprint like Argon2id or scrypt, so evaluate the gap between server CPU performance and adversarial GPU/ASIC optimization. In environments with specific compliance mandates, properly implemented and configured PBKDF2-HMAC can be a practical choice; still choose iteration counts per current guidance, benchmark, and review periodically.

## 5. Salt, Pepper, and Cost: Three Non-Interchangeable Mechanisms

A **salt** is random data generated **uniquely per password** and usually stored with the hash. Two users sharing a password with different salts get different hashes; an attacker cannot apply one shared precomputed table verbatim across all records.

A **work factor** specifies the amount of work for **each trial**. If you only enlarge the salt while using SHA-256 directly, attackers still evaluate every candidate very rapidly.

A **pepper** is an additional secret kept outside the DB—for instance in a secret manager/HSM—and should only be used when the organization can manage, authorize, recover, and rotate it properly. A pepper can increase resilience when **only the DB leaks**, yet loses its expected value if leaked alongside the application and data.

| Mechanism | Primary Problem Solved | Does Not Solve on Its Own |
| --- | --- | --- |
| Independent salt | Prevents precomputation reuse, hides identical passwords across accounts | A weak password can still be guessed |
| Work factor / memory hardness | Makes each candidate costlier | Does not protect if the attacker already has the right password |
| Separately stored pepper | Adds an off-DB secret to the data-breach model | Joint secret/DB compromise, lost pepper, or broken rotation |
| Rate limiting / MFA | Protects online login paths and mitigates leaked passwords | Does not throttle offline guessing on leaked hash dumps |

Delegate salt generation to a **maintained password hashing library** using a secure random source. Never derive salts from current time, username, or a constant string. Never modify the hash format or salt/pepper combination with ad-hoc formulas.

## 6. Choosing Parameters by Measuring on Real Systems

There is no single KDF parameter set right for every system. The goal is achieving reasonably high cost for adversaries while keeping legitimate login verification within acceptable latency, memory, and operational budgets.

### Step 1 — Choose a Library and Baseline

Prefer a library with stable **Argon2id** support, safe salt generation, format-aware verification, and rehash checks. Select initial parameters from up-to-date library documentation or expert guidance; the illustrative values in this lesson (**64 MiB, 3 passes, 1 lane**) are not mandatory targets.

For scrypt, bcrypt, or PBKDF2, pick parameters from each algorithm's own documentation. Never copy Argon2id `m`/`t`/`p` values onto another algorithm.

### Step 2 — Benchmark Both Hash and Verify

Measure on hardware and environments close to production:

- Latency of `hash` on password creation/change and `verify` on login.
- p50, p95, p99, CPU, working RAM, and throughput across concurrency levels.
- Overhead of memory allocation/deallocation, queues, garbage collection, or container limits.
- Differences across machine types/CPU architectures, core counts, NUMA, memory caps, and library versions.

Each benchmark should run multiple samples with proper warm-up and synthetic test passwords. Never record real passwords in benchmarks or logs.

### Step 3 — Estimate Memory Capacity

Suppose **illustratively** one Argon2id operation uses 64 MiB and the system allows at most 40 concurrent verifications:

```text
Approximate KDF memory = concurrent verifications × memory_cost per verification

40 × 64 MiB = 2,560 MiB ≈ 2.5 GiB

Deployment RAM also requires:
  + runtime and application memory
  + DB/cache clients, buffers, queues, and overhead
  + headroom for spikes and co-located services
```

This is **not** a complete sizing forecast. Real behavior is also constrained by CPU, memory bandwidth, and the library's threading policies. For instance, multiple containers each capping at 40 concurrent verifications can drive total node load substantially higher without a shared resource budget.

### Step 4 — Test Under Adverse Traffic

Benchmark edge scenarios as well:

- Many legitimate users logging in simultaneously right after a service restart.
- Automated sources continuously submitting wrong passwords across many accounts.
- Distributed IPs targeting a single account (distributed guessing).
- High volumes of requests with input strings near the length limit.
- Concurrent spikes in MFA calls, slow DB connections, or memory-heavy sibling workers.

Request caps, concurrency limits, and memory bounds keep the endpoint from collapsing while running expensive KDFs. Never rely on excessively heavy KDF parameters as the sole defense against online brute force.

### Step 5 — Document Policy and Upgrade Plan

Explicitly record algorithm, version, parameters, input normalization policy, and benchmark baselines. Monitor over time and raise settings as server capacity or the threat landscape evolves. Stored hash records must retain enough information to **verify legacy records** after default settings change.

## 7. Python Example: Argon2id with Salt, Verification, and Hash Upgrades

This example uses `argon2-cffi` to demonstrate the core flow. Parameters are **illustrative for learning configuration**; benchmark and consult current documentation before real-world use.

```python
# Install in project environment: python -m pip install argon2-cffi

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB per hash/verify operation
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_password_hash(password: str) -> str:
    # Library generates a unique random salt for each hash.
    # Never store the original password in the DB or logs.
    return password_hasher.hash(password)

def verify_and_upgrade(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False, None

    # Legacy hashes can still be verified even after current settings change.
    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(candidate)

    return True, None
```

**Proper application usage:**

1. Enforce input size policies and abuse limits before expensive KDF calls.
2. Look up the account's password verifier; handle nonexistent accounts without easily leaking existence via messages or timing gaps.
3. Run `verify_and_upgrade`; on failure, return a generic authentication error and emit minimal telemetry without logging passwords.
4. On success, complete additional requirements like MFA/risk checks per policy before issuing a session.
5. If a new hash is returned, update the DB **conditionally**: replace only if the old hash was not already changed by a concurrent login or password update.
6. The new record has its own fresh salt; never reuse the old salt when rehashing.

This example focuses on the password KDF and **omits** rate limiting, session management, password resets, race-condition handling, auditing, and incident response. Those components must be integrated in production systems.

An Argon2id string produced by the library may look like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

This is a **format template**, not a real hash value. The format carries algorithm, parameter, salt, and derived output details so verification and upgrades work accurately. Never split strings manually to compare hashes yourself; use the library's `verify` API.

## 8. Illustrative Benchmark and Reading Results

Benchmarks should run **in a controlled test environment** under representative load. A single run is usually insufficient because OS and hardware behavior fluctuates.

Reference script (not a production benchmark suite):

```python
import statistics
import time

from argon2 import PasswordHasher, Type

ph = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
)

test_password = "synthetic-test-password-only"
latencies_ms = []

# Sequential illustration; does NOT replace concurrent load testing.
for _ in range(30):
    t0 = time.perf_counter()
    encoded_hash = ph.hash(test_password)
    ph.verify(encoded_hash, test_password)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    latencies_ms.append(elapsed_ms)

print("Median (hash + verify):", statistics.median(latencies_ms), "ms")
print("Worst sample:", max(latencies_ms), "ms")
```

This sample measures **both hash and verify in one loop**, so do not interpret it as the latency of a **single verify**. When evaluating logins, measure verify separately against pre-generated hashes and record p95/p99 across multiple concurrent request levels. Benchmark using synthetic data and proper test resource limits.

A helpful results table for operational decisions might record:

| Configuration | Median Verify (ms) | p95 Verify (ms) | RAM per Call | Safe Concurrency | Notes |
| --- | --- | --- | --- | --- | --- |
| Argon2id m/t/p — Config A | *Measure on system* | *Measure on system* | *Measure* | *Measure* | Baseline |
| Argon2id m/t/p — Config B | *Measure on system* | *Measure on system* | *Measure* | *Measure* | Increased RAM |
| scrypt N/r/p — Config C | *Measure on system* | *Measure on system* | *Measure* | *Measure* | Fallback |
| PBKDF2-HMAC — Config D | *Measure on system* | *Measure on system* | *Measure* | *Measure* | Compatibility |

Never enter guessed numbers in measurement columns. Latency on a developer laptop does not prove the service can handle production traffic.

## 9. KDF Cost and Denial-of-Service Exposure

Because password KDFs are intentionally expensive, the login endpoint can be abused to **exhaust server resources**. An attacker does not need to know valid passwords to force the system into heavy verifications against existing accounts.

```mermaid
flowchart TD
    A["Login request over TLS"] --> B["Validate size and rate limits"]
    B --> C{"Proceed?"}
    C -->|No| D["Reject/throttle/challenge per policy"]
    C -->|Yes| E["Apply concurrent KDF cap and queue limits"]
    E --> F["Load credential, run password KDF verify"]
    F --> G{"Valid?"}
    G -->|No| H["Log minimal error, generic response"]
    G -->|Yes| I["MFA / risk check; issue session if passed"]
```

Coordinated defense layers:

- **Multi-dimensional rate limiting:** by account, traffic source, and automation signals; avoid IP-only rules or permanent account lockouts after a few failures.
- **Pre-KDF input limits:** set a password length cap generous enough for passphrases yet bounded; cap request body size to block oversized strings.
- **Queues and concurrency limits:** bound maximum concurrent KDF operations to CPU/RAM budgets. Under overload, reject or shed load gracefully rather than letting queues grow unbounded.
- **Resource monitoring:** alert on verify p95/p99, throttled requests, peak memory, OOM events, timeouts, and auth failure rates.
- **MFA/passkeys:** reduce impact of guessed or reused passwords; these controls do not replace KDFs for accounts still using passwords.
- **Consistent responses:** avoid leaking account existence; timing-equalization mitigations must stay within the KDF budget so they do not create a cheap DoS vector.
- **Secondary paths:** password reset, OTPs, email links, or mobile APIs also require abuse controls and must not bypass login protections.

**A common mistake:** "More RAM for Argon2id is always safer, so set it right up to the server's memory ceiling." Such settings can cause a handful of simultaneous legitimate logins to fail or let attackers exhaust resources easily. The goal is **controlled high cost** tied to an operational budget.

## 10. Upgrading Work Factors Across the Password Lifecycle

As hardware improves or recommendations evolve, a system may need higher KDF parameters. Never update settings and assume all old hashes became stronger: legacy hashes still encode the old parameters.

### Safe Upgrade Flow

1. Store hashes in a format identifying algorithm and parameters, such as the encoded string provided by the library.
2. When a user logs in, verify using the exact algorithm, salt, and parameters embedded in the **existing hash**.
3. Upon successful verification, if the hash uses an outdated algorithm or parameters, compute a new hash from the **verified original password** using current settings and a fresh salt.
4. Update conditionally so you do not overwrite a newer hash from a concurrent password change or parallel request.
5. For accounts inactive for a long time, consider a secure password change or recovery workflow. Original passwords cannot be extracted from hashes for offline conversion.
6. Track the share of records still on legacy settings and plan legacy support deprecation when appropriate.

Migrating from bcrypt/PBKDF2 to Argon2id follows the same principle, requiring a **compatible verifier** for each hash format. If legacy records were **truncated at 72 bytes by a bcrypt library**, understand the exact behavior before upgrading to avoid silently changing password semantics.

**Never rehash an old hash as if it were the original password.** Wrapping an extra KDF around an old hash string is not equivalent to hashing the real password anew and creates security and compatibility complications.

## 11. Common Misconceptions About "Resource-Intensive KDFs"

| Misconception or Flawed Implementation | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Faster hashes are always better." | High speed lets attackers test huge numbers of passwords offline | Use a password KDF with a work factor |
| "Just use SHA-256 plus a salt." | Salt does not make each trial significantly costlier | Choose Argon2id/scrypt/bcrypt/PBKDF2 appropriately |
| "Argon2id makes GPUs useless." | Attackers can still optimize or parallelize | Understand memory hardness raises **cost**, not immunity |
| "Increasing `p` multiplies RAM by `p`." | In Argon2id, `m` denotes total working memory for one computation per algorithm spec | Read API docs, measure directly, distinguish concurrent requests |
| "My machine's cost equals the attacker's cost." | Hardware architectures and economics differ | Use threat models and standards guidance, not one local benchmark |
| "Crank KDF until logins take several seconds." | Hurts UX and creates DoS risk | Benchmark under load, measure p95/p99, enforce resource budgets |
| "Salts must be kept secret." | Salts are stored with hashes; their purpose is per-record uniqueness | Generate unique random salts; manage a pepper if an external secret is needed |
| "100,000 PBKDF2 rounds equal Argon2id `t=100000`." | Units and algorithm designs differ completely | Never compare raw parameter numbers across algorithms |
| "Changing settings upgrades old hashes automatically." | Old hashes retain their original parameters | Verify under old format, rehash after valid verification |
| "Rate limiting stops hash cracking if the DB leaks." | Offline guessing bypasses the API | Use sufficiently costed KDF, unique salts, strong passwords, and DB security |
| "With a KDF, login API protection isn't needed." | The KDF itself can be abused to exhaust resources | Rate limiting, concurrency caps, MFA, and load monitoring |

## 12. Design Review Checklist

| Verification Item | Review Question |
| --- | --- |
| Suitable algorithm | Is a maintained password KDF used rather than a direct general-purpose hash? |
| Unique salt | Does each password have a sufficiently random salt, never intentionally shared across accounts? |
| Explicit parameters | Do stored hashes record the algorithm version and parameters needed for verification? |
| Real hardware cost | Have latency, CPU, and RAM been measured in a production-like environment? |
| Concurrency capacity | Are concurrent verifications and peak memory explicitly capped? |
| Offline resilience | Have you accounted for a hash + salt DB leak where rate limits no longer apply? |
| Online resilience | Are rate limiting, anomaly detection, MFA/passkeys, and KDF saturation controls in place? |
| Unicode / long inputs | Is input handling consistent with no silent truncation, especially for bcrypt? |
| Upgrades | Are legacy hash verification, rehash checks, and safe updates on login implemented? |
| Secrets and logs | Are plaintext passwords omitted, and tokens/peppers/hashes kept out of arbitrary logs? |
| Periodic operations | Is there a cadence to review parameters, legacy hash ratios, and load metrics? |

## 13. Scenario Exercise

An application runs **4 authentication server instances**, each with tight memory limits. The engineering team plans to migrate from PBKDF2 to Argon2id using an illustrative configuration of **64 MiB per verification**. Each server can receive dozens of simultaneous login requests.

**Question 1.** Can each server allow 80 concurrent Argon2id verifications simply because CPU still has idle headroom?

**Suggested answer:** No. 80 runs × 64 MiB already equals roughly 5 GiB of core KDF working memory, excluding application memory and overhead. Set concurrency limits from the RAM budget and load testing.

**Question 2.** Why does increasing verify latency from a low level to a high level not prove an attacker can only test proportionally fewer candidates as measured on a single server?

**Suggested answer:** GPU/ASIC hardware, memory bandwidth, parallel architectures, and algorithmic optimizations can differ substantially. Distinguish server-load benchmarks from adversary cost estimates.

**Question 3.** If a legacy PBKDF2 record remains in the DB, does switching the application default to Argon2id convert that record into Argon2id?

**Suggested answer:** No. It must be verified with the legacy format and parameters, then rehashed from the original password after successful verification.

**Question 4.** In a DB breach scenario, why does a 5-requests/minute rate limit fail to protect legacy hash records?

**Suggested answer:** Attackers test candidates offline against the copied data without hitting the login endpoint. Rate limits only apply to the online service.

**Question 5.** If a server handles heavy KDF parameters cleanly for 1 user, why must it still be benchmarked at hundreds of requests?

**Suggested answer:** Memory and CPU scale with concurrent operations, while memory bandwidth, queuing, and co-located services can trigger severe latency or OOM failures. Validate with representative load, p95/p99 metrics, and throttling controls.

## 14. Knowledge Self-Check

**1. Is a "slow" password KDF a design flaw?**  
No. Tunable cost is an intentional property to make bulk guessing expensive. The engineering task is picking a **balanced cost** for both defense and operations.

**2. Does memory-hard mean weak passwords become unguessable?**  
No. Very common passwords may still be among the earliest guesses; a KDF only raises per-trial cost.

**3. What does Argon2id `memory_cost=65536` in `argon2-cffi` mean?**  
The unit is KiB, so this represents 64 MiB for one execution per library configuration.

**4. Why is a work factor still needed alongside unique salts?**  
Salts curb reuse of precomputed results and hide password matches across records; work factors make each guess consume CPU/memory/time.

**5. Is bcrypt `cost=12` equivalent to Argon2id `time_cost=12`?**  
No. Mechanisms, scales, and resource designs differ; consult each algorithm's documentation and benchmarks.

**6. When should a hash be upgraded in the login flow?**  
After **successfully verifying the original password**, compute a new hash with current settings and update conditionally. Long-term plaintext password storage is unnecessary.

**7. Does a KDF replace MFA, rate limiting, or session protection?**  
No. Those defend against online attacks and account takeover; a KDF primarily raises per-candidate guessing costs, especially if hashes leak.

## Summary

A secure password KDF is built to **consume controlled resources**: expensive enough to raise offline guessing costs, yet sustainable for real-world authentication traffic. Argon2id and scrypt add memory requirements; bcrypt relies heavily on a CPU work factor; PBKDF2 relies on HMAC iterations. Use unique salts, trusted verification libraries, load benchmarks when selecting parameters, concurrency limits to prevent DoS, and hash upgrades upon successful logins. KDF strength, password quality, and login-flow defenses must be engineered together.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing Argon2id, scrypt, bcrypt, PBKDF2, salts, peppers, and work factors.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id structure, memory, time, and parallelism parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters and resource characteristics.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on passwords, verifiers, and authentication controls.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — online brute-force defense and login-flow protection.
