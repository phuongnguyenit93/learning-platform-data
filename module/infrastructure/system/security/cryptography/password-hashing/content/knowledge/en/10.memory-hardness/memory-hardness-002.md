# Memory cost: memory expenses in password hashing

## 1. What is memory cost?

**Memory cost** is the amount of memory an algorithm requires to process a single computation, particularly during password hash generation and verification. For a **memory-hard** password key derivation function (*password KDF*), increasing the memory requirement can force an adversary to spend more resources when attempting to test many passwords in parallel.

The **Memory cost** lesson sits in the **Memory hardness** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's goal is storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login protection.

After this lesson, you will be able to:

- Distinguish **memory cost**, **time cost**, memory bandwidth, latency, and parallelism.
- Explain why a memory-hard KDF can raise the cost of offline password guessing attacks on CPUs, GPUs, and specialized hardware.
- Read and tune the memory parameters of **Argon2id** and **scrypt**, and contrast them with the cost parameters of **bcrypt** and **PBKDF2**.
- Estimate RAM budgets when multiple login requests run concurrently and identify denial-of-service risks.
- Design a safe benchmarking, resource-limiting, and hash-upgrading workflow.

## 2. Why is memory hardness needed?

Suppose a system stores `SHA256(password)`. SHA-256 is designed to process data rapidly with a small internal state. If the hash table is leaked, an adversary can run huge numbers of candidate password hashes on their own hardware. Adding a random salt makes outputs differ across accounts, but **does not make each individual SHA-256 call slow enough**.

A password KDF raises the cost of each attempt. Within this:

- **Time cost** increases the amount of work or number of computation passes.
- **Memory cost** requires a substantial working memory region per computation.
- **Memory hardness** is a design property ensuring that reducing memory usage forces the computation to perform substantial extra work or accept other trade-offs.

As a result, a memory-hard algorithm can force scaling to thousands of concurrent attempts to demand significantly more RAM/VRAM, memory bandwidth, and power. This puts pressure on **attack deployment cost**, in addition to raising computation round counts.

### Illustrating constraints under parallel guessing

Suppose a KDF configuration requires roughly **64 MiB of working memory** per attempt. To run concurrently:

| Active attempts | Working memory by simple multiplication |
| ---: | ---: |
| 1 | 64 MiB |
| 10 | 640 MiB |
| 100 | 6,400 MiB (equivalent to 6.25 GiB) |
| 1,000 | 62.5 GiB |

These numbers are only **estimates of the KDF memory region**, excluding OS, runtime, library, queue, or buffer memory. Nor do they mean every attack must retain that exact footprint: an adversary can batch work, use multiple devices, or accept **time–memory trade-offs**. Larger memory does not mechanically equate to absolute security.

## 3. CPUs, GPUs, and time–memory trade-offs

GPUs and accelerators can execute many computations in parallel. With fast hashes, multiplying compute cores typically yields a massive guessing speedup. A memory-hard KDF forces each attempt to require an additional working memory region and data accesses, making **memory capacity and bandwidth** constraints alongside compute core counts.

```mermaid
flowchart TD
    A["Adversary holds password hashes and salts"] --> B["Generate candidate password list"]
    B --> C["Wants to test many candidates concurrently"]
    C --> D{"Does the KDF require large memory?"}
    D -- "No" --> E["Mainly bounded by compute operations and hardware"]
    D -- "Yes" --> F["Requires more memory, bandwidth, and resources per attempt"]
    F --> G["Run fewer parallel attempts or provision more resources"]
    G --> H["May choose trade-off: less memory, more computation"]
    E --> I["Check candidates against target hash"]
    H --> I
```

A **time–memory trade-off** means an implementation or attack can save memory by recomputing part of the data, at the expense of additional time, operations, or other costs. Memory-hard algorithms strive to make such trade-offs **sufficiently expensive**.

This must be understood accurately:

1. Memory hardness **does not render GPUs helpless**. GPUs still have large VRAM and high bandwidth; an adversary can provision multiple GPUs or other hardware.
2. You cannot deduce an adversary's guessing speed solely from the number of MiB configured on the server. You must consider the algorithm, version, parameters, implementation efficiency, budget, and hardware optimization potential.
3. The goal is to **raise the economic and resource cost** of password guessing; no configuration guarantees a common password will not be found on the first attempt.
4. Dividing memory into blocks and creating dependencies between accesses is part of the KDF's design. Simply allocating a large array next to a SHA-256 call **does not produce** a memory-hard password KDF.

## 4. Memory cost in Argon2id

**Argon2id** is the Argon2 variant widely used for password hashing. It combines memory-access characteristics to balance resistance against memory-related attacks while limiting certain side-channel leaks through access patterns. When choosing it for a new system, use a maintained library rather than implementing the algorithm yourself.

Three commonly seen parameters:

| Parameter | Meaning | Unit / interpretation |
| --- | --- | --- |
| `m` or `memory_cost` | Memory budget for a single Argon2 call | Usually expressed in **KiB** in PHC format and common APIs. |
| `t` or `time_cost` | Number of memory passes | Not a count of milliseconds; the same `t` can run faster/slower on different machines. |
| `p` or `parallelism` | Number of parallel lanes | Affects work partitioning and performance; **not a direct multiplier on total memory `m`**. |

Example of a PHC-formatted hash string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

Here:

- `m=65536` KiB = **64 MiB** of memory configured for **the entire Argon2id operation**.
- `t=3` is the number of passes.
- `p=1` is one parallel lane.
- The `<...>` segments are placeholders, not a real salt or hash.

When increasing `p` from 1 to 2 while keeping `m` fixed, **do not assume** total memory doubles from 64 MiB to 128 MiB. Argon2 distributes working memory across lanes; beyond the algorithmic memory region, real implementations also have their own overhead and allocations. Parameters also have validity constraints per the standard/library.

### What happens when increasing `m`?

Increasing `m` can make a computation harder to organize on memory-constrained hardware, but it also requires the verifying server to allocate more RAM. How much latency rises also depends on `t`, `p`, memory bandwidth, core count, and resource contention. Thus **there is no rule that "doubling `m` doubles security"**.

One way to compare when benchmarking is to hold the other two parameters constant and measure levels such as `m=32768`, `65536`, `131072` KiB. These are purely **illustrative measurement points** (32, 64, 128 MiB), not mandatory levels or universal recommendations for every application.

Additionally, `m` is the **memory footprint during a single computation**, not the storage size of a password hash in the database. The stored hash string remains small; large memory is only needed while running hash creation or verification.

## 5. Memory cost in scrypt

**scrypt** is also a password KDF designed to require substantial memory during computation. Its common parameters are:

| Parameter | Role |
| --- | --- |
| `N` | Primary cost factor; in standard scrypt interfaces, `N` is a power of 2 greater than 1. |
| `r` | Relative block size, heavily affecting the working memory region. |
| `p` | Work parallelization parameter, changing total operations; does not automatically multiply the primary memory region by `p` in all implementations. |

With typical scrypt configurations, the **dominant working memory region** can be estimated as:

\[
M_{\mathrm{core}}\approx128\times N\times r\ \text{bytes}.
\]

For example, `N = 2^{15} = 32768`, `r = 8`:

\[
128\times32768\times8
=33\,554\,432\ \text{bytes}
=32\ \text{MiB}.
\]

This is **not the exact total real-world RAM** of every API: there are buffers, overhead, parallelization handling, and application memory. `p` affects total work and implementation behavior; multiple concurrent scrypt calls will increase total RAM demand according to the number of tasks actually running.

Do not blindly accept `N, r, p` parameters from untrusted strings without bounds, because configurations exceeding RAM/CPU budgets can stall verification. Use vetted libraries and restrict allowed configurations.

## 6. Putting memory cost in context with other KDFs

| Algorithm | Memory characteristics | Cost tuning | Role in selection |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, allows setting memory budget and pass count. | Tune `m,t,p` alongside latency, RAM, and throughput benchmarks. | Often the preferred choice for new systems when supported by libraries/infrastructure. |
| **scrypt** | Memory-hard with large memory requirements depending on `N,r`. | Tune `N,r,p` and enforce resource limits. | Suitable choice when Argon2id cannot be used or compatibility constraints apply. |
| **bcrypt** | Primary cost tied to computation and work factor, relatively small memory footprint. | Tune cost; incrementing by one roughly doubles the work. | Common in legacy systems; watch the 72-byte input limit in many implementations. |
| **PBKDF2-HMAC** | No large memory cost parameter comparable to Argon2id/scrypt. | Tune iteration count and choose PRF/HMAC. | Useful when specific standardization or compatibility requirements apply. |
| **Standalone SHA-256** | Uses tiny memory, runs fast. | No standard password work factor. | **Do not use directly** for password storage, even with a salt. |

These algorithms are designed with different goals and structures. Protection levels cannot be compared merely by raw numbers like `m=65536`, `N=32768`, `cost=12`, or `iterations=600000`. One must inspect the corresponding standards, attack scenarios, and measurements.

A **salt** is random data, unique per password hash, stored alongside the hash and does not need to be secret. It prevents sharing precomputed hash results across multiple accounts, whereas memory cost raises the expense of each KDF attempt. A **pepper**, if present, is an additional secret managed separately from the database; it serves a different role from a salt and cannot replace memory hardness.

## 7. Memory cost and resource budgets during login

Memory cost does not apply solely to the adversary: the password-verifying server must execute the exact same KDF. When many users log in concurrently, the number of running KDF tasks can become the decisive factor for service capacity.

Suppose an instance runs Argon2id with `m=65536` KiB (64 MiB). Counting only algorithmic memory:

\[
M_{\mathrm{KDF,total}}\approx C\times64\ \text{MiB}
\]

where `C` is the number of KDF calls **concurrently holding memory**, not the total number of HTTP requests queued.

| `C`: concurrent calls | RAM for KDF regions (estimate) |
| ---: | ---: |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |
| 50 | 3.125 GiB |
| 100 | 6.25 GiB |

A machine with 4 GiB of RAM should not blindly assume it can run 50 concurrent 64 MiB verifications: the OS, runtime, DB queries, queues, and other requests all consume memory. Library memory allocation and deallocation also carry overhead. **Process peak memory must be measured**, rather than merely multiplying `m` and treating it as a hard limit.

### Latency and throughput are two distinct quantities

A single verification taking 150 ms does not mean the server can serve exactly `1/0.15` requests per second. Across multiple workers, throughput is shaped by CPU, memory bandwidth, concurrent calls, queues, and resource contention.

For example, if 40 KDF calls are active at 64 MiB/call, the estimated working memory is 2.5 GiB. If the active KDF concurrency cap is 8, the remaining requests must wait in a bounded queue or be throttled by policy; all of them should not be launched immediately.

### Protecting against overload from failed logins

An attacker can continuously submit wrong passwords to force the server to execute memory-expensive KDFs, even without knowing real accounts. Therefore, raising memory cost must be paired with:

1. **Multi-signal rate limiting** by account, IP, and risk signals to curb automated logins without relying solely on IP.
2. **Caps on genuinely concurrent KDF calls**, queue size, wait timeouts, and total RAM budget.
3. **Limits on input data size and allowed KDF parameters**, especially when supporting legacy hash formats.
4. **Monitoring latency, memory allocation errors, CPU/RAM, 429/503 responses, and login failure rates** without logging passwords.
5. **Appropriate login error messages**, avoiding account enumeration and avoiding lockout mechanisms easily abused to block legitimate users.

When handling non-existent accounts using a dummy hash to reduce timing discrepancies, the simulated KDF operation also consumes CPU/RAM. This design must share the same resource budget and rate limits on the login path.

## 8. Measuring and choosing memory cost in a real environment

A "secure" configuration also depends on hardware, load profile, and target protection level. Therefore, never take measurements solely from a developer's laptop as a production decision. You can follow this process:

1. **Pick a starting point** based on security guidance and current library versions, such as the OWASP Password Storage Cheat Sheet and RFC 9106 for Argon2id.
2. **Test several parameter sets** on production-like machines; vary `m` and evaluate explicitly alongside `t` and `p`.
3. **Measure individually** hash generation and verification times using test data, with warm-up and multiple iterations to reduce noise.
4. **Measure under realistic load**, recording p50/p95/p99 latency, throughput, peak RAM, CPU, queue wait, and failure behavior under overload.
5. **Test worst-case scenarios**: bursts of invalid requests, many distinct accounts, password creation/change flows, and runs on lower-spec nodes.
6. **Select a configuration within budget** and document the decision; review periodically as hardware, libraries, threats, or load change.

### Example: timing Argon2id with Python

This example uses `argon2-cffi`. The memory cost levels are **illustrative test values** and must be weighed against the test machine's RAM capacity. Each hash generates a unique random salt and test password data is generated via CSPRNG—never use real passwords:

```python
from statistics import median
from time import perf_counter
import secrets

from argon2 import PasswordHasher
from argon2.low_level import Type


def measure_verify(memory_cost_kib: int, repeats: int = 8) -> float:
    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_cost_kib,
        time_cost=3,
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )
    demo_password = secrets.token_urlsafe(24)
    stored_hash = hasher.hash(demo_password)
    hasher.verify(stored_hash, demo_password)  # Warm-up

    durations_ms = []
    for _ in range(repeats):
        started = perf_counter()
        assert hasher.verify(stored_hash, demo_password)
        durations_ms.append((perf_counter() - started) * 1000)

    return median(durations_ms)


for mem_kib in [32 * 1024, 64 * 1024]:
    print(mem_kib // 1024, "MiB:", measure_verify(mem_kib), "ms median")
```

This snippet measures only **single-call verify latency**, not actual RAM or p95/p99 under load. To evaluate memory cost, add **peak resident memory / working set** metrics from the OS or proper observability tooling. Python-only memory profilers tracking Python object allocations may miss native memory allocated by the Argon2 library. Never run heavy load benchmarks on production systems serving live users.

### Experiment result recording template

| Field to record | Example data type (not actual test results) |
| --- | --- |
| KDF and library version | Argon2id, application/library version |
| Parameters | `m`, `t`, `p` |
| Infrastructure | Core count, RAM limit, instance/worker count |
| Latency | Median, p95, p99 during verify |
| Memory | Process peak RSS/working set, KDF memory per task |
| Load | Requests/sec, concurrent KDF tasks, queue depth |
| Overload behavior | Timeouts, rejection errors, rate-limit counts |
| Decision | Accepted configuration, rationale, next review date |

## 9. Memory cost in the password storage and verification lifecycle

Memory parameters must be stored alongside the hash or in equivalent metadata. At login, the verifier **reads the parameters of the old hash**, rather than swapping in the new `m` and hoping it matches.

```mermaid
flowchart TD
    A["User enters password"] --> B["Fetch hash with algorithm, salt, m/t/p"]
    B --> C["Verify using stored hash parameters"]
    C --> D{"Password matches?"}
    D -- "No" --> E["Return generic login error and log event"]
    D -- "Yes" --> F{"Hash configuration outdated?"}
    F -- "No" --> I["Proceed to account checks and MFA"]
    F -- "Yes" --> G["Generate new hash with current memory cost, new salt"]
    G --> H["Conditional update anchored on old hash"]
    H --> I
    I --> J["Issue session only after all conditions pass"]
```

Example of the `argon2-cffi` API supporting detection of hashes needing upgrade:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_prepare_upgrade(password: str, old_hash: str):
    try:
        current_hasher.verify(old_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(old_hash):
        return True, current_hasher.hash(password)
    return True, None
```

The function returns `(True, new_hash)` when the password is correct and the hash needs upgrading, and `(True, None)` if it already meets the configuration. When saving `new_hash`, the application should perform a conditional update on `old_hash` so it does not overwrite a password just changed by another session. Rehashing generates a **new salt** alongside the new parameters.

If a legacy record uses bcrypt, scrypt, or PBKDF2, it must be verified using the **exact legacy algorithm/format**, and only then can an Argon2id hash be generated from the entered password. You cannot convert an old hash directly into an Argon2id hash without knowing the password. Accounts that have not logged in for a long time may require a password reset flow.

Increasing memory cost is not a sufficient solution when passwords are weak or already compromised. It must be combined with hard-to-guess passwords, checks against common/leaked passwords, random salts, MFA, and proper session management.

## 10. Common pitfalls and mitigations

| Mistake | Consequence or misconception | Appropriate practice |
| --- | --- | --- |
| "Memory-hard means GPUs cannot crack passwords." | GPUs still have VRAM and adversaries can provision multiple devices. | Evaluate by realistic attack cost; avoid absolute security promises. |
| "Increasing Argon2id `p` from 1 to 2 doubles total RAM `m`." | Confuses parallelism with the total memory parameter. | Read `m` units correctly, understand lane partitioning, and measure real overhead. |
| "Memory cost is the size of the hash stored in the DB." | The stored hash is far smaller than the RAM working set during computation. | Distinguish stored data from KDF computation resources. |
| "Having a 16-byte salt eliminates the need for memory cost." | Salt does not prevent guessing common passwords against a single record. | Combine unique salts with a password KDF and hard-to-guess passwords. |
| "More RAM is always better." | Can cause OOM/DoS when many users log in concurrently. | Benchmark and cap concurrent computations. |
| "Simply multiplying `N*r*p` gives exact scrypt RAM." | Dominant memory depends mainly on `N,r`; plus overhead and `p` handling. | Use the proper estimation formula and measure peak memory. |
| "Use current configuration parameters to verify all old hashes." | Causes failed verifications or locks out older accounts. | Parse algorithm, salt, and parameters from each hash; rehash after valid login. |
| "Protect against offline guessing using login rate limits." | Rate limits do not restrict attempts against a stolen hash dump. | Use an appropriate KDF; separately protect the login path and credential storage. |
| "One verify takes 200 ms, so an attacker can only guess 5 times/second." | Ignores multi-core, GPUs, distributed hardware, and attack optimizations. | Treat 200 ms as a server metric, not a global ceiling on the adversary. |

## 11. Scenario exercises

**Scenario A — Server runs out of RAM after config change.** A service raises Argon2id `m` from 64 to 128 MiB and permits 60 concurrent verify calls.

*Analysis:* The KDF memory alone may require roughly **7.5 GiB**, excluding runtime, DB, and other services. You must inspect active call counts, per-instance RAM budgets, concurrency limits, and wait timeouts. Lowering concurrency or tuning parameters via benchmarks may be required.

**Scenario B — User has password `123456`.** The hash is stored using Argon2id with large `m` and a unique salt.

*Analysis:* Memory cost makes each attempt more expensive, but if the adversary tests that password among their first candidates, they will still find it very early. You must block common/breached passwords, encourage long, unique passwords, and add MFA.

**Scenario C — Comparing two options on a laptop.** PBKDF2 and Argon2id both take 120 ms for one verify; the project team concludes both options have identical GPU resistance.

*Analysis:* Equal CPU latency does not prove equal attack cost. Argon2id imposes a memory constraint whereas PBKDF2 primarily relies on computation loops; you must evaluate algorithmic properties, hardware, and attack scalability as well.

**Scenario D — Legacy accounts fail to log in after updating memory cost.** The application computes a new Argon2id hash with a new salt and string-compares it against the stored old hash.

*Analysis:* Use the `verify` API to read parameters and salt from the stored hash. Only after successful verification should you create a hash with the new memory cost and a new salt, then conditionally update it.

### Memory cost deployment checklist

- [ ] Understand memory hardness as a way to raise attack costs, not a guarantee that GPUs cannot process it.
- [ ] Select an appropriate password KDF, preferring Argon2id when libraries and infrastructure support it; use a unique random salt per hash.
- [ ] Distinguish Argon2id `m,t,p` from scrypt `N,r,p`; use the correct memory units.
- [ ] Estimate working memory and measure peak RAM, latency, and throughput under concurrent verification.
- [ ] Enforce rate limits, input length bounds, active KDF task caps, and queue size limits.
- [ ] Validate bounds on KDF parameters read from stored data.
- [ ] Store algorithm/version/cost/salt in the hash or versioned metadata for long-term verification.
- [ ] Upgrade hashes upon valid password verification, generating a new salt and performing a conditional update.
- [ ] Pair offline defense with strong passwords, backup protection, MFA, and login monitoring.
- [ ] Re-evaluate configurations when user volume, hardware, or security guidance changes.

## 12. Takeaways

**Memory cost is the memory budget of creating or verifying a password hash.** With Argon2id and scrypt, memory consumption serves as a resource constraint that makes testing many passwords in parallel more expensive. It complements time cost and salts in an offline-guessing defense model, but does not replace password unpredictability.

Legitimate servers pay the exact same memory cost, so every decision to raise `m` or `N,r` must be accompanied by load measurements, RAM budgeting, concurrent KDF limits, and anti-DoS controls. Systems must verify each hash using its stored parameters, then upgrade to the new configuration once the correct password is provided.

### References

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — design, memory, time, and parallelism parameters of Argon2.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt mechanics and `N,r,p` parameters.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, work-factor tuning, and hash migration.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password protection and verification.
