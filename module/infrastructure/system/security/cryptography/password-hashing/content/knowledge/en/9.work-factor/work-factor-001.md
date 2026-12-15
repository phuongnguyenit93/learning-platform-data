# What Is a Work Factor in Password Hashing?

## 1. Concept and Objective

A **work factor** is a parameter or set of parameters that controls the amount of resources required to compute and verify a password hash. Those resources may be **processing time, number of operations, memory**, or a combination of these factors. The goal is to make every password-guessing attempt more expensive for someone holding a stolen hash, while the system can still verify legitimate logins at an acceptable cost.

The lesson **"What Is a Work Factor"** belongs to the **Work factor** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salt usage, cost tuning, hash upgrades, and login flow protection. The work factor is one of the bridges between **cryptographic algorithm selection** and **real-world operational capacity**.

After this lesson, you can:

- Explain how the work factor affects the cost of a legitimate verification and an offline guessing attempt.
- Distinguish the cost parameters of Argon2id, bcrypt, scrypt, and PBKDF2 without confusing values across algorithms.
- Build a benchmarking workflow on a real system, including latency and concurrent load.
- Understand how to store parameters, upgrade the work factor over time, and avoid self-inflicted denial of service.

## 2. Why Do Passwords Need a Hash with Tunable Cost?

A general-purpose cryptographic hash function such as SHA-256 is designed to process data **fast**. This is an advantage when verifying file integrity, but a disadvantage if used directly to store passwords:

```text
Do not store:
    SHA256(password)
    SHA256(salt || password)

Should store:
    PasswordKDF(password, random_salt, work_factor_parameters)
```

When holding a copy of the password hash table, an adversary can run checks against candidate passwords on their own; they do not need to send requests to the login endpoint. A very fast hash allows testing more candidates within the same time and budget.

A password KDF (password-based key derivation function) intentionally makes each check resource-intensive. With Argon2id and scrypt, **memory** is a major part of the cost; with bcrypt and PBKDF2, the parameters primarily increase computational work. The work factor controls that cost level.

A password hash record typically needs to contain:

```text
algorithm | algorithm_version | cost_parameters | random_salt | derived_hash
```

In this structure, the salt prevents hashes from easily sharing precomputed results; the **work factor** makes an individual guess more expensive. The salt is allowed to be public, and the work factor is not a secret either. **Decryptable encryption** of passwords does not replace password hashing: the application does not need to recover the original password, only to verify the password just entered.

### Adversary Cost Model

Suppose an adversary plans to test `G` candidates, and their hardware performs an average of `R` checks per second for the **algorithm and parameter set under consideration**. Then:

\[
T_{\text{scan}}\approx\frac{G}{R}
\]

This is the **time to exhaust the candidate set**, not the guaranteed time to find a password. An adversary can find common passwords within the very first few guesses; meanwhile, `R` varies with GPU/CPU, memory, parallelism, implementation, and the adversary's budget.

Illustrative example with **one million candidates**:

| Assumed adversary speed | Time to exhaust one million candidates |
| --- | --- |
| 10,000 candidates/second | About 100 seconds |
| 1,000 candidates/second | About 16 minutes 40 seconds |
| 100 candidates/second | About 2 hours 47 minutes |

The speeds above are **not benchmarks of a specific algorithm or GPU**. They only illustrate the principle: reducing checks per second increases the cost of scanning a candidate set. Do not deduce that if "verification time on the server equals 100 ms," the adversary can only try 10 passwords/second; the adversary can use multiple processors, hardware acceleration, and run in parallel.

## 3. What Does the Work Factor Measure?

"Higher cost" must be made concrete through different quantities:

| Quantity | Meaning | Impact when increased |
| --- | --- | --- |
| **CPU time / iteration count** | CPU work required to compute or verify a hash. | Typically makes each attempt slower; increases CPU usage on the legitimate server. |
| **Memory cost** | Amount of memory required while running the KDF. | Makes running many concurrent attempts demand more RAM / memory bandwidth. |
| **Parallelism** | How the algorithm splits work into parallel lanes or tasks. | Can change performance and resource usage; **does not mean increasing it increases security linearly**. |
| **Latency** | Time from the start to the completion of a verification. | Affects login experience and response time. |
| **Throughput** | Number of verifications completed per second under multiple requests. | Determines system capacity during concurrent logins. |

Two systems with the same verification time on one CPU **do not necessarily have the same resistance against an adversary's accelerated hardware**. A KDF with a large memory requirement can make scaling across many processes/devices different from a KDF that mainly repeats small operations.

The work factor is evaluated by the **specific algorithm configuration**, not by the length of the hash string. Increasing the digest size from 32 to 64 bytes does not automatically increase guessing cost proportionally.

## 4. Work Factors of Common Password KDFs

| KDF | Common parameters | How to understand the work factor | Things to watch out for |
| --- | --- | --- | --- |
| **Argon2id** | `m` (memory cost), `t` (time cost), `p` (parallelism) | Cost includes both memory and multiple processing passes; configured per infrastructure needs. | `m` is usually expressed in KiB in PHC format and common APIs; must bound concurrent computations. |
| **bcrypt** | `cost` or log rounds | Computational work grows nearly exponentially with cost; increasing by 1 usually roughly doubles the cost. | Primarily compute-based; many implementations have a 72-byte input password limit. |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | Has tunable memory and computational work requirements. | `N` is usually a power of 2; must measure RAM, bound values, and avoid arbitrary parameters from untrusted data. |
| **PBKDF2-HMAC** | `iterations` count, HMAC/PRF function | Increasing iterations makes computational cost grow nearly linearly within the same implementation. | Store PRF, iteration count, salt, and output length explicitly; lacks the memory-hard properties of Argon2id/scrypt. |

You cannot directly convert `bcrypt cost=12` into `Argon2id t=12`, or treat PBKDF2's `600,000 iterations` as greater than Argon2id's `t=3` merely because the number is larger. **The units of measurement and work structures differ**; comparisons must be made by measuring the exact algorithm, parameters, and environment while accounting for attacker capabilities.

### 4.1. Argon2id: Time, Memory, and Parallelism

Argon2id is typically preferred for new systems when supported by the environment and libraries. Example of a PHC-formatted hash string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded_salt>$<encoded_hash>
```

The `<...>` segments are merely placeholders. Here `m=65536` KiB equals **64 MiB**, `t=3` is the number of passes over memory, and `p=1` is the parallelism level. This is an **illustrative configuration**, not a mandatory default for every product.

- Increasing `m` raises memory demand; this can limit the advantage of running many parallel guesses when the adversary is constrained by RAM or memory bandwidth.
- Increasing `t` generally increases the amount of work performed, though actual timing changes also depend on the machine, library, and other parameters.
- `p` controls the number of parallel lanes; it affects CPU utilization and can alter latency/throughput. **Do not choose `p` by simply setting it to the maximum number.**

When tuning Argon2id, consider `m`, `t`, `p`, response time, memory needed for multiple concurrent verifications, and the system's resource budget together.

### 4.2. bcrypt: Exponential Cost

With bcrypt, the work factor is typically a `cost` number (also called log rounds). Within the same version and implementation, increasing from `cost=11` to `cost=12` usually **roughly doubles** the amount of work:

```text
cost 11 -> relative work ~ 2^11
cost 12 -> relative work ~ 2^12
cost 13 -> relative work ~ 2^13
```

These values only illustrate the relative doubling property, **not a fixed number of milliseconds** on every CPU. Increasing several steps in a row can cause latency to rise sharply. Note the input length processing limit of many bcrypt libraries, typically **72 bytes**, and check how your library version handles passwords exceeding that limit; never silently truncate passwords in a way that loses information.

### 4.3. scrypt: Memory-Bounded Cost

In standard scrypt configurations, the primary working memory can be estimated using:

\[
M_{\text{main}}\approx128\cdot N\cdot r\text{ bytes}.
\]

For example, with `N=2^15`, `r=8`, the primary memory is approximately **32 MiB**. Actual memory also includes overhead, buffers, and implementation details; the `p` parameter also affects total computational work. Do not treat this formula as an exact hard cap on allocated RAM.

Do not copy arbitrary scrypt parameters from an untrusted hash string into the computation function without bounds checking, because overly high parameters can exhaust the service's RAM or cause excessive waiting.

### 4.4. PBKDF2: Iteration Count

PBKDF2-HMAC applies a PRF repeatedly according to `iterations`. Holding the PRF, inputs, and environment constant, increasing the iteration count from `i` to `2i` typically nearly **doubles** computational cost. However, increasing iterations does not turn PBKDF2 into a memory-hard KDF; its strengths and weaknesses against specialized hardware differ from Argon2id and scrypt.

When using PBKDF2, the record must store the HMAC algorithm (for example, HMAC-SHA-256), iteration count, salt, and output. Recommended values in security guidance change over time and context; consult current guidance and benchmark rather than treating one iteration count as sufficient forever.

## 5. Work Factor and the Threat Model

A work factor is effective when placed within the right attack model:

```mermaid
flowchart TD
    A["Password hash table exposed"] --> B["Adversary reads algorithm, salt, parameters, and hash"]
    B --> C["Select candidate password"]
    C --> D["Run KDF with the record's work factor"]
    D --> E{"Output matches?"}
    E -- "No" --> C
    E -- "Yes" --> F["Candidate password found"]
    F --> G["May attempt login or reuse elsewhere"]
```

Because guesses happen on the adversary's hardware, application rate limiting **does not directly restrict** the number of offline attempts. Defense requires a combination of:

1. **A unique random salt** per hash to prevent sharing precomputed results across records.
2. **A password KDF with appropriate cost** to make each individual guess more expensive.
3. **Long, unique, hard-to-guess passwords**, because very common passwords can sit right at the front of candidate lists.
4. **Protecting database and backup access** to reduce the probability of an adversary obtaining the hashes.
5. **MFA, rate limiting, and session management** to reduce impact when a password is exposed or an adversary tests passwords through an endpoint.

An adversary can also spend more money to add CPU/GPU cores, use distributed infrastructure, or prioritize common passwords. Because the **same password hash** can be computed across many hardware configurations, no single formula can promise to convert a "work factor" into a guaranteed number of safe days.

## 6. Tuning the Work Factor on a Real System

A work factor that is too low reduces offline guessing cost; a work factor that is too high can increase login time and exhaust CPU/RAM when many requests arrive concurrently. The tuning process must consider both **defensive strength** and **service availability**.

### 6.1. Define Requirements Before Measuring

- User types, devices, password verification infrastructure, and account criticality.
- Normal login volume, traffic spikes, and expected concurrency.
- Target p50, p95, p99 latency and CPU, RAM, and queue limits in production.
- Threat model if the database is exposed: unique salt, whether a pepper exists, backup protection, and MFA usage.
- Compatibility or compliance constraints that may affect choosing Argon2id, bcrypt, scrypt, or PBKDF2.

If the application runs across servers with different specs, you must benchmark on the corresponding machine classes; results from a developer's laptop are insufficient for production decisions.

### 6.2. Measure Single-Operation Cost and Cost Under Load

At minimum, record `hash` time during registration/password change and `verify` time during login. Measure across multiple iterations to reduce the impact of system noise. Then measure **multiple concurrent verifications** to observe throughput, tail latency, and peak memory.

Python example using `argon2-cffi`, run in a test environment, **without using real passwords**:

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_password = "benchmark-only-value"
samples_ms = []

for _ in range(10):
    stored_hash = hasher.hash(demo_password)  # New salt for each hash
    start = perf_counter()
    assert hasher.verify(stored_hash, demo_password)
    samples_ms.append((perf_counter() - start) * 1_000)

print("verify median (ms):", round(median(samples_ms), 1))
print("verify slowest sample (ms):", round(max(samples_ms), 1))
```

This example only measures **single-verification latency** in one process; 10 samples and the slowest sample cannot represent production p99. You need load testing with realistic request volume, worker/instance counts, memory limits, and actual deployment setup. Do not log real passwords or real hash strings in benchmark logs.

### 6.3. Calculate Memory Budget and Concurrency

If each Argon2id task requires **64 MiB** under the chosen configuration, the KDF memory region alone for 50 truly concurrent tasks can require roughly:

\[
50\times64\text{ MiB}=3200\text{ MiB}\approx3.125\text{ GiB}.
\]

This estimate **excludes overhead**, application memory, other requests, buffers, or OS resources. Scaling to 100 concurrent tasks requires about 6.25 GiB just for the 64 MiB per task. Therefore, you must calculate limits on concurrent KDF tasks, RAM/CPU budgets, timeouts, and behavior when the queue is full.

Do not simply raise the work factor until a single request runs right up against the timeout threshold; doing so can allow peak login bursts or invalid requests to push the system into overload.

### 6.4. Practical Tuning Workflow

1. Choose a maintained password KDF library and a starting configuration based on current security guidance, such as the OWASP Password Storage Cheat Sheet.
2. Test on deployment hardware, comparing multiple parameter sets; record latency, throughput, CPU, and memory.
3. Test high load and scenarios with many failed requests; apply rate limiting, concurrent verification limits, and appropriate backpressure policies.
4. Select a parameter set that raises cost for the adversary while meeting infrastructure budgets and operational targets; document the rationale and review date.
5. Monitor after deployment and re-evaluate when hardware, user volume, libraries, or security guidance change.

To avoid self-inflicted DoS, validate both inputs and parameters read from stored hashes. A tampered hash with an excessively high cost must not cause the application to stall indefinitely or allocate RAM outside its budget. At the same time, never arbitrarily truncate passwords or transform inputs inconsistently between hash creation and verification.

## 7. Work Factor in the Password Hash Lifecycle

Parameters must be **stored alongside the hash** or in equivalent metadata so accounts created at different times can still be verified. For example, the Argon2id format already embeds `m,t,p`, while bcrypt stores the cost in the hash string. Every login must verify using the **old hash's parameters**, rather than recomputing with the new configuration and comparing two strings with different salts.

When a user enters the correct password, the system can generate a new hash using the current cost:

```mermaid
flowchart TD
    A["Receive password over secure channel"] --> B["Look up account and current hash"]
    B --> C["Verify using exact old algorithm, salt, and work factor"]
    C --> D{"Password correct?"}
    D -- "No" --> E["Record failure and return generic error"]
    D -- "Yes" --> F{"Is hash outdated?"}
    F -- "No" --> I["Continue account policy and MFA"]
    F -- "Yes" --> G["Compute new hash with current cost and new salt"]
    G --> H["Conditional update matching old hash"]
    H --> I
    I --> J["Issue session only after all authentication checks pass"]
```

**Illustrative example** of verification and upgrade planning:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_plan_rehash(password: str, stored_hash: str):
    try:
        current_hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        return True, current_hasher.hash(password)
    return True, None
```

The function returns `(True, new_hash)` when the password is valid and the parameters need upgrading, or `(True, None)` if no upgrade is needed yet. At the application layer, perform a **conditional update** on the old hash value so you do not accidentally overwrite a password just changed in another session:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Generating the new hash uses a **new random salt**; the verifier must continue supporting legacy hashes during the transition period. If migrating from bcrypt or PBKDF2 to Argon2id, first verify using the exact legacy library/format, then compute the Argon2id hash after the user enters the correct password. You cannot directly convert an old hash into a new hash of the original password without having the password itself.

Upgrading hashes does not replace MFA or account-status checks. In login policy, **a correct password is only a necessary condition** to issue a session.

## 8. Common Mistakes When Choosing a Work Factor

| Mistake | Why is it problematic? | How to handle it |
| --- | --- | --- |
| "More iterations is always better." | Excessively high cost can slow logins, exhaust server RAM/CPU, and invite DoS. | Choose based on benchmarks and infrastructure budgets, with concurrency limits. |
| Using `SHA256(password)` and manually looping SHA-256 thousands of times. | Non-standard design and usually lacks memory-hard properties. | Use a dedicated password KDF whose parameters are managed by a trusted library. |
| Looking only at single-verify time on a personal machine. | Does not reflect production hardware, p95/p99, concurrent load, or adversary hardware. | Measure in a representative environment, including latency, throughput, and RAM. |
| Directly comparing Argon2id `t=3` with bcrypt `cost=12`. | Parameters have different meanings and scales. | Evaluate based on each algorithm's properties and measurements. |
| Raising cost in config without preserving old parameters. | Previously created hashes may fail verification if old parameters are unknown. | Store algorithm/version/cost/salt in a self-describing record or explicit metadata. |
| Hashing with a new salt and comparing against the stored hash at login. | Even a correct password produces a different string due to the different salt. | Call the library's `verify(stored_hash, password)` function. |
| Believing a high work factor compensates for password `123456`. | Adversaries can guess it on the very first attempt. | Combine weak-password checks, long random passwords, and MFA. |
| Raising cost while ignoring rate limiting. | Adversaries can exhaust CPU/RAM via the login endpoint. | Apply multi-signal rate limiting, control concurrent KDFs, monitor, and shed/throttle load. |
| Upgrading cost without a strategy for inactive accounts. | Legacy hashes persist; you cannot rehash automatically without knowing the password. | Maintain bounded legacy verifier support or use password reset flows when needed. |

## 9. Scenario Exercises

**Scenario A — The benchmark tool reports 80 ms.** The development team runs Argon2id on a laptop and concludes "the server can handle 100 logins per second."

*Analysis:* A single request taking 80 ms does not prove throughput under load. You must consider core count, memory per task, memory bandwidth, concurrent requests, and high tail latency in production. Run representative load tests before selecting parameters.

**Scenario B — Raising bcrypt cost from 10 to 14.** A deployment observes verification time rising sharply despite an increase of only 4 units.

*Analysis:* Because work grows roughly as `2^cost`, four steps can increase computational cost by around 16x in the same environment. Configuration changes must be measured and rolled out with control.

**Scenario C — Database exposure.** A service used Argon2id with good salts and cost, yet many users had common passwords.

*Analysis:* The work factor raises the price of each attempt; it does not prevent common candidates from sitting at the top of guessing lists. Handle the incident, consider forced password resets, monitor anomalous logins, and enforce session management and MFA depending on impact.

**Scenario D — Raising parameters breaks logins for older accounts.** The service replaces all verifications with hashing under the new cost and comparing strings against the stored hash.

*Analysis:* The verifier must read the cost **used when the old hash was created**. Only after the password verifies successfully should the system compute a hash with the current cost and a new salt, then perform a conditional update.

### Implementation Checklist

- [ ] Define the offline attack model and operational requirements before tuning cost.
- [ ] Choose an appropriate password KDF, preferring Argon2id when supported; use a unique random salt per hash.
- [ ] Understand the distinct meanings of `m,t,p` (Argon2id), `cost` (bcrypt), `N,r,p` (scrypt), and `iterations` (PBKDF2).
- [ ] Measure latency, throughput, CPU, memory, and concurrent load on representative infrastructure.
- [ ] Bound resource consumption during verification, especially for parameters read from hash data.
- [ ] Store full algorithm, version, cost, and salt; support verifying records across different eras.
- [ ] Have a rehash path with a new salt after correct password entry, updating data conditionally.
- [ ] Integrate rate limiting, anomaly detection, hard-to-guess passwords, MFA, and session protection.
- [ ] Review the work factor periodically as hardware, libraries, or security guidance evolve.

## 10. Key Takeaways

**A work factor is the resource cost paid per password hash computation**, intended to slow down offline password guessing after hashes are exposed. Argon2id and scrypt factor in memory cost, whereas bcrypt and PBKDF2 primarily tune computational work. The cost level must be calibrated to the algorithm, hardware, concurrent load, and threat model; there is no single right number for every service.

Store parameters with the hash, verify legacy records with their exact original configuration, and upgrade to the new cost after a password is entered correctly. Salts, strong passwords, rate limiting, MFA, and incident response processes are essential complementary defenses; a work factor alone cannot solve all authentication risks.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — guidance on choosing password KDFs, work factors, salts, and rehashing.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 design and parameters.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt computational and memory cost parameters.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — practices for protecting authentication secrets.
