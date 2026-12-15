# GPUs and password cracking

A system might limit users to five failed login attempts, yet what happens if an attacker obtains a copy of the database containing **password hashes**? They no longer need to submit each guessed password to the server: every attempt can be computed on their own hardware. GPUs (*graphics processing units*) are of particular concern because they can execute huge numbers of similar computations in parallel. That is why storing passwords with a single SHA-256 pass, despite being a trustworthy cryptographic hash for other purposes, is unsuitable for resisting offline guessing.

The **"GPUs and password cracking"** lesson belongs to the **Memory hardness** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module's goal is storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, cost tuning, hash upgrades, and protecting the login flow. This lesson explains **why GPUs can accelerate password testing**, **how memory-hard KDFs alter that advantage**, and **how to choose suitable configurations for defensive systems**.

## 1. What is offline password guessing?

**Password cracking** in the context of this lesson is the process of finding the original password by guessing candidates and checking them against available verification data. In an **offline** attack, the adversary possesses a copy of the verifier, for example:

```text
account_id: 42
password_verifier: "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>"
```

The string above only illustrates the PHC format: `<salt>` and `<hash>` are placeholders, not a real verifier. A verifier typically stores **the algorithm name, version, salt, cost parameters, and hash value**. This data suffices to test candidate passwords, without directly revealing the original password.

An adversary can repeat a loop:

```mermaid
flowchart TD
    A[Read verifier copy] --> B[Pick candidate password]
    B --> C[Compute password hash with stored salt and cost]
    C --> D{Output matches verifier?}
    D -->|No| B
    D -->|Yes| E[Correct candidate guessed]
    E --> F[Risk of password abuse if no other layers exist]
```

When this process runs on the hardware of whoever holds the copy, **API rate limiting, CAPTCHA, or temporary login lockouts do not directly limit the number of computations**. MFA can reduce account takeover risk even after a password has been guessed, but it does not slow down offline hash attempts.

If the database stores **plaintext passwords**, the attacker does not need to guess. If the database stores passwords with **two-way encryption** and the decryption key is also leaked, passwords can be decrypted en masse. Because authentication only needs to check an entered password, the right approach is **purpose-built password hashing**, not a readable password storage mechanism.

## 2. Why do GPUs have an advantage when testing many passwords?

Both CPUs and GPUs can perform cryptographic computations, yet they are optimized for different workload profiles.

| Characteristic | General-purpose CPU | General-purpose GPU |
| --- | --- | --- |
| Primary processing model | Fewer powerful cores, flexible with branching and diverse tasks | Many parallel processing units suited to large batches of similar tasks |
| Fast, repeated hashing across many candidates | Executable, but concurrent tasks are bounded by architecture | Can process huge numbers of independent candidates simultaneously |
| Capacity to hold large compute state per candidate | System RAM is typically large, yet compute threads and bandwidth are bounded | High VRAM and bandwidth, yet per-task memory and resources are finite |
| Real-world performance | Depends on algorithm, SIMD, cache, software | Depends on algorithm, VRAM size, bandwidth, parallelism, implementation |

Suppose many independent candidates must be tested using a fast hash function. Each candidate can follow identical rules without exchanging much data with other candidates. This workload fits splitting into thousands of similar tasks and running on a GPU. GPUs can also accelerate some implementations of PBKDF2 or bcrypt, though the speedup varies by algorithm and hardware.

A GPU **does not magically know the password** and cannot invert any hash via a special operation. It makes testing many candidates more efficient. With a sufficiently strong random password and a vast search space, bulk guessing can still remain infeasible within the adversary's budget.

### "Fast hashing" is an asset elsewhere, but a liability for password storage

SHA-256 is very useful for integrity checks or as a building block in HMAC. However, storing only `SHA-256(password)` or `SHA-256(salt || password)` allows each candidate password to be checked at relatively low cost. A salt prevents sharing precomputed tables and yields different hashes for identical passwords, yet **does not turn SHA-256 into a password hashing algorithm with a meaningful work factor**.

**Memory hardness** addresses part of the problem: designing a computation where running many candidates concurrently requires **a lot of memory** and uses that memory in a way not easily replaced by a few extra operations. Argon2id and scrypt are two key examples.

## 3. What does memory-hard mean?

A **memory-hard** algorithm is designed to require substantial memory during computation. If an adversary does not allocate enough memory, they may be forced to recompute intermediate values, access slower memory, or reduce how many attempts run simultaneously. Those choices can raise time, hardware, and energy costs.

Three properties must be distinguished:

1. **Memory capacity:** how large a working memory region does one hash require?
2. **Memory bandwidth and access pattern:** how must the computation read/write memory regions, and does resource contention arise?
3. **Computational cost and parallelism:** how many steps are in each hash, and how many hashes can run simultaneously?

A memory-hard password KDF tries to make saving memory via repeated recomputation (*time–memory trade-off*) **expensive**, rather than guaranteeing that saving memory is impossible. Many GPUs have large VRAM and very high bandwidth; memory-hard hashing **raises guessing costs**, and does not mean "GPUs cannot run Argon2id."

### Illustration: VRAM capacity and parallel attempts

Suppose a device has exactly **16 GiB of available VRAM** for the task under consideration and each Argon2id call uses roughly **64 MiB of working memory**. Looking strictly at capacity:

```text
16 GiB = 16 × 1,024 MiB = 16,384 MiB

Theoretical number of 64 MiB regions held concurrently:
floor(16,384 / 64) = 256
```

| Assumed working memory per hash | Maximum memory regions by dividing 16 GiB |
| ---: | ---: |
| 16 MiB | 1,024 |
| 32 MiB | 512 |
| 64 MiB | 256 |
| 128 MiB | 128 |
| 256 MiB | 64 |

**This is neither hashes/second nor the exact number of GPU tasks that can truly run concurrently.** The example deliberately uses capacity division alone: real VRAM also reserves space for runtime, buffers, and other data; execution threads, bandwidth, latency, memory fragmentation, and scheduling all alter actual outcomes. An adversary can run multiple sequential batches or use multiple devices. When raising memory cost, what can be deduced directly is that **memory demand per attempt rises**, not that cracking time increases by the exact same ratio.

```mermaid
flowchart LR
    A[Memory cost per hash increases] --> B[More RAM or VRAM needed per attempt]
    B --> C[Fewer working regions fit in the same capacity]
    B --> D[Pressure on bandwidth and hardware cost]
    C --> E[Lower achievable throughput under many conditions]
    D --> E
    E --> F[Higher offline guessing cost]
```

This diagram is a qualitative model, not a guarantee of a specific cost-increase ratio across every GPU. To evaluate a configuration, one must weigh memory **and** compute, time, and parallelism parameters.

## 4. Comparing algorithms from a GPU perspective

| Algorithm | Characteristics relevant to GPUs and offline guessing | Parameters to watch |
| --- | --- | --- |
| **Direct SHA-256/MD5 for passwords** | Fast hash, independent candidates, highly favorable for bulk testing; unsuitable for password storage | Lacks an appropriate guessing-resistant cost |
| **PBKDF2-HMAC** | Increases compute via many PRF rounds; still relies primarily on CPU/GPU compute rather than large memory | PRF, `iterations` count, output length |
| **bcrypt** | Tunable cost scaling by powers of two; many attempts can still run in parallel on suitable hardware | `cost`, version, typical 72-byte input limit |
| **scrypt** | Uses significant memory per configuration, imposing memory costs across many candidates | `N`, `r`, `p`, and implementation memory limits |
| **Argon2id** | Tunable memory, passes, and parallelism; typically preferred for new password hashing where well supported | `m` (KiB), `t`, `p`, version |

### 4.1. Argon2id: memory cost, time cost, and parallelism

An Argon2id verifier commonly uses a PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
```

- **`m`:** working memory, typically expressed in KiB. For instance `m=65536` is 64 MiB.
- **`t`:** number of passes, increasing work; actual latency must be measured.
- **`p`:** degree of parallelism within one execution. Never infer total RAM as `m × p`; total memory is configured by `m` plus implementation overhead.

Raising memory cost can make each candidate demand more RAM/VRAM; raising time cost adds passes. The two cost dimensions complement each other, yet there is no universal formula converting `m,t,p` into "passwords tested per second on a GPU." Measure on defensive infrastructure and consult current research/guidance on resistance against parallel hardware.

**Argon2id** combines properties of Argon2i and Argon2d to balance protection requirements, including concerns over data-dependent memory accesses. For new systems, use a well-maintained library instead of rolling custom variants or hand-optimizing memory-filling routines.

### 4.2. scrypt: memory and compute cost

scrypt is also a memory-hard password-based KDF. A common estimate for the primary working memory portion is:

```text
memory_bytes ≈ 128 × N × r

Example: N = 2^15 = 32,768 and r = 8
memory_bytes ≈ 33,554,432 bytes ≈ 32 MiB
```

`p` affects total work and may affect actual memory depending on implementation. The formula above **does not include all overhead, buffers, or all forms of parallel execution**. scrypt configurations must follow the validity constraints of the algorithm and library API; do not compare scrypt's `N` with Argon2id's `m` as if they shared the same unit.

### 4.3. bcrypt and PBKDF2: slowing down via computation

bcrypt has a cost factor approximately of the form `2^cost`. For example, raising cost from 11 to 12 roughly doubles the core work; actual speed varies by environment. bcrypt has a long track record, though it was not designed with flexible large memory-capacity parameters like Argon2id/scrypt and typically has a 72-byte input limit.

PBKDF2 repeats a pseudorandom function, such as HMAC-SHA-256, for a configured number of rounds. Given the same PRF and output length, doubling the round count roughly doubles computation. Although it can be made very time-consuming, it still differs from the memory-hard model: an attacker with suitable parallel hardware can exploit compute capacity.

**Do not interpret this to mean bcrypt or PBKDF2 are "insecure" in all circumstances.** Existing systems, platform constraints, or compliance requirements may make them an appropriate choice. Use correct parameters and libraries, plan upgrade paths, and evaluate risk per system.

## 5. How do salt and pepper affect GPU testing?

A **salt** is a unique random value per hash creation, usually stored alongside the verifier. Two accounts with the same password but different salts yield different hash outputs. On a database dump containing many accounts, per-record salts reduce the utility of shared precomputed tables and require evaluating candidates against each corresponding salt.

Remember: **a salt is not secret**. If an attacker obtains the verifier, they usually know the salt as well. A salt does not stop an adversary from running GPUs, does not turn a weak PIN into a strong one, and does not replace algorithmic cost.

A **pepper** is an optional secret kept server-side outside the password verifier database, such as in a secret manager or HSM. If an attacker steals only the database without the pepper, a sound pepper design can add another barrier. However, a pepper requires key management, access control, and a plan for secret loss or compromise; it is not another variant of a salt.

| When data is read without authorization | What the adversary knows | Remaining effective defense |
| --- | --- | --- |
| Salt only | Public random value; no verifier to test against | Salt need not be hidden |
| SHA-256 hash and salt | Data to test candidates against a fast hash | Salt blocks shared precomputed tables, but testing each candidate remains cheap |
| Argon2id verifier and salt | Data to test candidates at the record's cost | Each attempt must pay memory and compute costs |
| Verifier without separately protected pepper | Missing a server-side secret if peppering is designed properly | Pepper can add cost/barriers depending on design |
| Plaintext passwords from leaked logs or DB | Immediate knowledge of the original secret | Password hashing elsewhere cannot compensate for plaintext leaks |

Although salts may be public, **never expose password verifiers via APIs or data exports**. If verifiers are extracted, an adversary can guess passwords offline; DB access controls, backup protection, limiting sensitive logs, and incident response remain critical.

## 6. Memory-hard does not mean "uncrackable"

There are four important limits when interpreting memory hardness:

1. **Weak passwords can still be guessed early.** If a user picks a very common password, the adversary may hit it among the first candidates. Even when each attempt is expensive, total attempts remain small.
2. **Attacker hardware can scale out.** Multiple GPUs, multiple machines, and diverse optimized implementations may be used. Memory cost raises expense rather than imposing an absolute mathematical bound on attempts.
3. **Time–memory trade-offs exist.** Some memory-reduction strategies recompute intermediate values, trading RAM for compute; their effectiveness depends on algorithm design and parameters.
4. **Modern GPUs have high memory and bandwidth.** Memory-hard KDFs do not make GPUs useless; they alter the resource problem and make massive acceleration harder under many conditions.

Accordingly, security reports should describe risk in terms of **passwords, hash configuration, hardware, parallelism, and attack budget**, rather than claiming "Argon2id is used so GPUs cannot crack it."

### Entropy and guessing rate are two independent factors

If a password is **drawn uniformly from N possibilities** and an attacker tests `q` distinct candidates, the probability of guessing correctly in that model is:

```text
P(guessed within q attempts) = min(q / N, 1)
```

A password KDF makes each attempt resource-intensive and can thereby shrink the `q` an adversary achieves within a fixed budget. It does not itself increase `N`. For human-chosen passwords, probability distributions are usually non-uniform; attackers try common candidates first, so `q/N` **is not a realistic predictor** without knowing how passwords were generated.

## 7. What cost does the defending system pay?

Memory-hard hashing makes offline guessing more expensive, yet it also consumes RAM/CPU when legitimate users log in. A system that benchmarks only **a single isolated hash** can miss severe issues when many users log in simultaneously.

Suppose one Argon2id call uses around **64 MiB of working memory**. If the server allows **100 concurrent verify calls**, the working memory alone may require around:

```text
100 × 64 MiB = 6,400 MiB ≈ 6.25 GiB
```

This excludes the web server, application heap, library memory, connection pools, the OS, and other processes. If a container is assigned a smaller RAM limit, accepting 100 concurrent hashing calls can cause out-of-memory errors or degrade service.

| Operational control | Purpose |
| --- | --- |
| Cap concurrent hash workers | Prevent hashing tasks from exhausting all RAM |
| Bounded queues and backpressure | Reject or defer gracefully under overload |
| Rate limiting and anomalous login detection | Reduce online requests consuming resources |
| Monitor p50/p95/p99, CPU, RAM, OOM, timeouts | Evaluate real-world latency and load capacity |
| Benchmark on production-like instances and containers | Avoid picking parameters solely from a personal machine |
| Protect all hash-creating endpoints | Registration, password change, and reset can also be abused |

**Never automatically lower cost whenever the server is overloaded.** New verifiers created with lower cost weaken defense if the database leaks. Instead, evaluate concurrency caps, infrastructure resources, and adjust deliberately under security policy.

## 8. Measuring Argon2id memory cost and latency in a learning environment

The following Python example uses `argon2-cffi` to time hash creation and verification for **two illustrative configurations**. They are not fixed recommendations for production. In real systems, verify against current security guidance, infrastructure limits, and concurrent load testing.

```python
from statistics import median
from time import perf_counter
from argon2 import PasswordHasher

LAB_PASSWORD = "example-only-long-random-password"

# memory_cost is in KiB, not bytes.
CONFIGS = [
    {"label": "A", "memory_cost": 32768, "time_cost": 2, "parallelism": 1},
    {"label": "B", "memory_cost": 65536, "time_cost": 3, "parallelism": 1},
]

for config in CONFIGS:
    hasher = PasswordHasher(
        memory_cost=config["memory_cost"],
        time_cost=config["time_cost"],
        parallelism=config["parallelism"],
        hash_len=32,
        salt_len=16,
    )
    hash_times_ms = []
    verify_times_ms = []

    for _ in range(5):
        start = perf_counter()
        verifier = hasher.hash(LAB_PASSWORD)
        hash_times_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(verifier, LAB_PASSWORD)
        verify_times_ms.append((perf_counter() - start) * 1000)

    print(
        config["label"],
        "memory_MiB=", config["memory_cost"] / 1024,
        "median_hash_ms=", round(median(hash_times_ms), 1),
        "median_verify_ms=", round(median(verify_times_ms), 1),
    )
```

Printed timings depend on CPU, RAM, background load, and library version. This program times only **a single thread** per configuration; it **does not measure VRAM, an adversary's GPU performance, or performance under concurrent load**. Never log test passwords, real passwords, or user verifiers. Peak RAM measurement and resource-contention testing must be carried out using observability tools suited to the system's environment.

### Interpreting metrics properly

If configuration B is slower than A on the test machine, we can say **the legitimate system needs more time to verify B on that machine**. We cannot conclude an adversary's GPU guessing rate drops by the exact same ratio; hardware, execution code, and memory utilization may differ.

To choose parameters responsibly, combine **current security recommendations** with **benchmarks on production-like infrastructure**. Both overly low and overly high configurations cause problems: too low lowers guessing costs, while too high makes the application vulnerable to overload.

## 9. Parameter selection workflow when concerned about GPUs

A pragmatic workflow can proceed in this order:

1. **Define the threat model.** Assume the DB or backups containing verifiers could leak; identify assets to protect and the risk of weak or reused user passwords.
2. **Choose a suitable algorithm.** For new systems, consider **Argon2id** before other algorithms unless platform/compliance rules dictate otherwise; scrypt is also memory-hard, while bcrypt/PBKDF2 have specific deployment cases.
3. **Take a starting point from current recommendations.** Do not copy parameters from a lesson or someone else's test machine as immutable values.
4. **Measure time, memory, and load resilience.** Benchmark hash/verify, p95/p99 latency, throughput, peak memory, behavior under concurrent requests, and container limits.
5. **Constrain authentication-path resources.** Provision an appropriate worker pool/queue, configure rate limiting, and monitor errors and traffic spikes.
6. **Store complete metadata.** Ensure verifiers record algorithm, version, salt, and parameters so legacy data can be verified when new configurations roll out.
7. **Upgrade across the lifecycle.** As libraries, hardware, and guidance evolve, verify with the old configuration and rehash with the new configuration once a valid password is entered.

```mermaid
flowchart TD
    A[Assess verifier leak risk] --> B[Choose Argon2id or suitable KDF]
    B --> C[Pick initial m, t, p per guidance]
    C --> D[Measure latency, RAM, CPU under load]
    D --> E{Meets security and SLO/resources?}
    E -->|No| F[Adjust config or infrastructure]
    F --> D
    E -->|Yes| G[Deploy, monitor, and plan upgrades]
```

Multi-node systems must deploy **support for verifying the new configuration** before enabling verifier generation with it. If some nodes cannot parse newer hashes, users may encounter login errors depending on which node serves the request.

### Upgrading hashes is more than editing parameters

Suppose an account currently has verifier `m=32768,t=2,p=1` and the system adopts a new configuration. You must not simply edit the string to `m=65536,t=3,p=1`: the stored hash was computed under the old parameters, so altering metadata causes verification to fail.

Correct upgrade flow:

```text
saved = database.get_password_verifier(user_id)
ok = password_hasher.verify(saved, password_input)
if not ok:
    return generic_failure()

if password_hasher.needs_rehash(saved):
    fresh = password_hasher.hash(password_input)   # new salt and cost
    database.update_if_unchanged(user_id, saved, fresh)

continue_authentication_and_check_mfa()
```

This is **pseudocode**, not an exact API shared by every library. A conditional update prevents overwriting concurrent password changes. Accounts that do not log in for long periods may need a password reset policy if you no longer wish to support very old algorithms/configurations.

## 10. Scenarios: when does memory hardness help?

### Scenario A — Leaked fast hashes

A service stores `SHA-256(password)` and a backup is copied. An attacker has data to rapidly test many candidate passwords; without salts, identical passwords even produce identical digests. **Remediation:** migrate to a password hasher with per-record salts and appropriate cost, assess breach scope, consider forced password resets, and check remaining backup copies.

### Scenario B — Argon2id with memory cost but common passwords

An application uses Argon2id with random salts and a well-evaluated memory cost. Some accounts still choose very common passwords. The adversary does not have to search the entire space to find those passwords. **Remediation:** block breached/common passwords, encourage password managers, unique passwords per service, and MFA. Memory hardness is one defense layer, not a substitute for password quality.

### Scenario C — Raising memory cost without enough RAM

A team quadruples memory cost without capping concurrent verify operations. When login requests spike, the service runs out of RAM and returns errors. **Remediation:** benchmark concurrency, configure worker limits, queues, and backpressure; re-verify SLOs before rolling out the new cost policy.

### Scenario D — Comparing Argon2id with PBKDF2 solely by "single-hash time"

Both configurations produce 200 ms latency on one CPU. That **does not prove** both impose identical GPU attack costs. One may require a large memory region while the other relies primarily on computation. **Remediation:** combine algorithmic understanding, security guidance, and performance measurements; avoid treating CPU latency as the sole metric of offline safety.

### Scenario E — Insider with read-only access to the accounts table

A support engineer has `SELECT` permission on the `users` table containing hashes, salts, and costs. If they obtain an export, they can guess passwords offline outside the system. **Remediation:** restrict verifier access via least privilege, protect backups/logs, use a proper KDF, monitor anomalous exports; if using a pepper, keep that secret behind a separate authorization boundary.

## 11. Misconceptions to avoid

| False statement | What to understand |
| --- | --- |
| "GPUs can decrypt any password hash." | GPUs accelerate certain candidate-guessing methods; purpose-built hashes have no direct decryption operation |
| "Argon2id makes it impossible for GPUs to run." | GPUs can still compute Argon2id; memory hardness aims to raise cost and erode practical advantages in many cases |
| "Only large `m` is needed; `t` does not matter." | Memory, time, parallelism, library, and system resources must all be considered; parameters play complementary roles |
| "`p=4` means Argon2id uses `4 × m` RAM." | `m` is typically total memory cost per invocation, not multiplied by `p` |
| "A 128-bit salt gives the password 128 extra bits of entropy." | Salts are public, make hashes unique, and hinder precomputed tables; they do not make passwords harder to guess |
| "A GPU with 16 GiB VRAM is guaranteed to run exactly 256 concurrent 64 MiB hashes." | 256 is merely theoretical capacity division; overhead, scheduling, bandwidth, and other resources apply |
| "A KDF taking 200 ms on CPU means an attacker can only test 5 passwords/second." | Attack speed depends on hardware, device count, and implementation; a CPU benchmark is not a GPU measurement |
| "With rate limiting, memory-hard hashing is unnecessary." | Rate limiting protects online; leaked verifier copies enable offline guessing |
| "With Argon2id, hashes never need updating as hardware advances." | Monitor libraries/guidance and raise cost/algorithms via a rehash workflow |

## 12. Checklist for designing password storage against GPU guessing

| Verification question | Sign of proper handling |
| --- | --- |
| Does the password verifier use a purpose-built hash? | Maintained Argon2id/scrypt or suitable alternative, with justified parameters |
| Is there a unique salt for every hash creation? | Random salt from CSPRNG, usually generated by the library and stored with the verifier |
| Are parameter units understood correctly? | Argon2id `m` in KiB; `t,p` measured; not confused with bcrypt/PBKDF2 costs |
| Was an attacker with GPUs and a DB copy considered? | Offline threat model, not relying solely on rate limiting |
| Are parameters grounded in current recommendations? | Documented basis, known algorithm and library versions |
| Was benchmarking performed under legitimate load? | Latency, throughput, RAM, CPU, p95/p99, and concurrency limits |
| Are online DoS controls in place? | Rate limiting, worker caps, queues/backpressure, and monitoring |
| Are algorithm, version, salt, and cost stored with the verifier? | Legacy hashes can be verified and rehashed without losing accounts |
| Are hash exposure and password logging restricted? | Least privilege on DB/backups/logs, never writing plaintext to telemetry |
| Are MFA and weak/common password checks enforced? | Additional layers to reduce usability of a guessed password |

## 13. Takeaways

- **GPUs are well suited to executing large numbers of independent candidate checks.** Using a fast hash like SHA-256 directly for passwords creates favorable conditions for offline guessing.
- **Memory-hard KDFs raise the resource cost per attempt.** Argon2id and scrypt force computations to use substantial memory; this can cap concurrency and raise hardware expenses, without rendering GPUs completely ineffective.
- **Argon2id has `m`, `t`, and `p` parameters** that must be interpreted accurately and measured on real infrastructure. Bcrypt and PBKDF2 mainly tune computational cost differently.
- **Salts, work factors, and hard-to-guess passwords solve distinct problems.** Salts limit output reuse, work factors make each attempt costlier, and password entropy determines the unpredictability of the underlying secret.
- **Never use a single-CPU benchmark to claim GPU cracking speeds.** You must understand memory bounds, bandwidth, hardware, implementations, and adversary budgets.
- **Design must preserve legitimate login availability.** Benchmark latency/concurrent load, govern CPU/RAM, and maintain a rehash path when costs change.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selecting Argon2id/scrypt/bcrypt/PBKDF2, configuring work factors, salts, peppers, and hash upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): memory-hardness goals, Argon2id variant, and `m,t,p` parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt design, roles of `N,r,p`, and memory cost.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): password verifier requirements, offline guessing resistance, and authentication flow protection.
