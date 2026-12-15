# What is memory hardness

**Memory hardness** (computational difficulty when memory is constrained) is a property of an algorithm that requires **a substantial amount of memory** to compute efficiently, while forcing any approach that uses less memory to pay an extra cost in computation, time, or data accesses. In password protection, an important goal of this property is to raise the cost of **testing candidate passwords at scale**, especially on specialized hardware capable of running many computations in parallel.

This lesson belongs to the **Memory hardness** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. To store and verify passwords securely, we need to distinguish password hashing from decryptable encryption, understand offline guessing threats, use a unique salt per record, select and tune the cost parameters of Argon2id, bcrypt, scrypt, and PBKDF2, as well as protect the entire login flow. Memory hardness explains **why Argon2id and scrypt intentionally consume memory**, and why merely increasing CPU iteration counts does not fully capture resistance against large-scale guessing.

## 1. Why does password hashing need to slow down attackers?

Suppose an application suffers a leak of its account table containing `username`, `salt`, `hash`, algorithm, and KDF parameters. Whoever holds this data can test candidate passwords one by one on their own hardware:

```text
Candidates P1, P2, P3, ...
           |
           v
Password KDF(candidate, leaked salt, stored parameters)
           |
           v
Compare against hash in database
           |
           +-- Equal -> correct candidate password found
           |
           +-- Different -> try next candidate
```

This is **offline guessing**. The attacker does not have to send each candidate to the login endpoint, so the application's rate limiting, CAPTCHA, and account lockout **do not directly slow down attempts against the dump**. The guessing speed depends on the KDF cost, hardware capability, available resources, and the quality of the chosen password.

Therefore, fast hash functions such as SHA-256 or SHA-512 used directly for password storage are unsuitable, even with a salt: their design prioritizes speed. Purpose-built password KDFs deliberately introduce **a cost per attempt**, so that legitimate verification remains acceptable while testing millions or billions of candidates becomes much more expensive.

A weak password like `123456` can still be guessed early even with a good KDF. A KDF increases the cost per attempt; it **does not increase the intrinsic entropy** of the underlying password. Memory hardness is one part of raising the guessing cost, not a mechanism that makes passwords "unbreakable".

## 2. What does memory hardness mean?

A *memory-hard* computation is designed so that during execution it must allocate, retain, and access a sufficiently large **working set**. If an implementation tries to reduce memory usage, it typically has to recompute discarded values or incur more accesses and higher latency.

Two ideas should be separated:

1. **Using a lot of RAM:** describes the amount of memory a single run of the algorithm requires under a specific configuration.
2. **Difficulty of reducing RAM while staying fast:** describes the *time–memory trade-off* when trying to run the same computation with less memory.

An algorithm is considered memory-hard when its data-dependency structure, block generation, and memory access pattern make saving memory carry **a significant penalty** under the algorithm's analytical model. Simply writing a program that allocates 1 GiB of RAM and never uses that RAM **does not create a memory-hard KDF**. Likewise, one cannot conclude an algorithm is memory-hard merely from a rising RAM usage graph.

### Intuitive illustration

Suppose an algorithm must generate many intermediate blocks and later blocks repeatedly depend on earlier ones:

```mermaid
flowchart LR
    A["Password + salt"] --> B["Initialize blocks"]
    B --> C["Fill memory region"]
    C --> D["Access / mix multiple dependent blocks"]
    D --> E["Produce KDF output"]
    C -.->|"If blocks are discarded too early"| F["Must recompute discarded data"]
    F -.-> D
```

This is a **conceptual diagram**, not an exact description of the Argon2id or scrypt loops. The key point is that the algorithm aims to limit the benefit of discarding memory to save on hardware costs.

## 3. Why does RAM matter for GPUs and specialized hardware?

A legitimate user normally only needs to compute the KDF a few times when creating or verifying a password. An attacker wants to check **many candidates across many accounts**, and can run attempts in parallel on GPUs, ASICs, or machine clusters.

To increase attempt throughput, an attacker may be constrained by several resources:

| Resource | Meaning in password guessing | How does memory hardness affect it? |
| --- | --- | --- |
| **Compute capacity** | Number of CPU/GPU/ASIC operations performed per second | Increases computation time if the algorithm requires many steps |
| **Memory capacity** | Number of working sets that can be held concurrently | Each attempt consumes additional RAM/VRAM, limiting concurrent attempts |
| **Memory bandwidth** | Amount of data that can be read/written per second | Frequent accesses force hardware to dedicate bandwidth across attempts |
| **Access latency** | Wait time to fetch required data | Data-dependent access patterns can make latency harder to hide |
| **Hardware/power cost** | Cost of memory, devices, operation, and cooling | Reduces the advantage of hardware optimized solely for operations per unit cost |

**Qualitative example:** if each attempt requires a 64 MiB working region, a device with 8 GiB of available memory cannot hold an unlimited number of 64 MiB working regions simultaneously. The capacity-only limit is around `8192 / 64 = 128` memory regions; in practice, the number of concurrent attempts is even lower because of OS memory, auxiliary data, bandwidth, compute, and algorithm organization.

Memory hardness can force scaling up concurrent attempts to require additional memory and bandwidth investment. **It does not mean GPUs are disabled**: GPUs still have high-speed memory, strong parallel compute, and optimized implementations. ASICs can also be optimized around the algorithm's structure and time–memory trade-offs. Therefore, one should not say a memory-hard KDF is "immune to GPUs" or has a fixed guessing speed across all hardware.

## 4. Time–memory trade-off

A simple way to describe this is to consider:

- `M`: the amount of memory the computation uses.
- `T`: the time to complete the computation.
- `M' < M`: an approach attempting to save memory.
- `T'`: the actual time when applying the lower-memory approach.

A memory-hard algorithm aims so that when memory is reduced significantly, the party executing it must pay **a substantial increase in time or computational work**:

\[
M' < M \quad\Longrightarrow\quad
\text{additional cost when attempting to complete the same computation}.
\]

This is not an inequality with a fixed multiplier: **the shape of the trade-off depends on the algorithm, parameters, and attack strategy**. There is no universal rule like "halving RAM always doubles execution time" for every KDF.

Some research evaluates the **time–memory product** or other hardware metrics when analyzing attacks, but those metrics have their own assumptions and models. `T × M` must not be treated as complete proof of real-world protection. A device can be bottlenecked by bandwidth, latency, parallelism, or operating cost beyond those two quantities.

### Adding memory differs from adding iterations

Suppose two options both make login on a server take around 200 ms:

- Option A uses very little memory and performs many CPU operations.
- Option B performs operations that depend on a substantial memory region.

Measuring equivalent time on a single CPU **does not prove** equivalent hash-cracking cost on GPUs/ASICs. When testing candidates at scale, the memory footprint and memory access speed can determine achievable parallelism and hardware cost.

Conversely, choosing a higher memory cost parameter is not **automatically** better if it overloads the login service or weakens resilience against online attacks. Offline guessing resistance must be balanced against the resources of the system serving legitimate users.

## 5. How do Argon2id, scrypt, bcrypt, and PBKDF2 differ?

All are options related to password hashing, but they impose costs on a guessing adversary in different ways.

| Algorithm | Primary cost mechanism | Practical memory hardness | Things to note |
| --- | --- | --- | --- |
| **Argon2id** | Tunable memory, pass count, and parallelism; combines properties of Argon2i and Argon2d | **Yes**, designed to impose memory cost and limit certain hardware optimizations | Usually preferred for new systems when libraries/infrastructure support it; requires tuning and choosing a maintained implementation |
| **scrypt** | Uses a large memory buffer via internal mixing and lookup steps; parameters `N`, `r`, `p` | **Yes**, aimed at making large-scale attempts memory-intensive | Need to understand how parameters affect memory and time; do not use un-evaluated defaults |
| **bcrypt** | Increases processing rounds via cost, with a relatively small, fixed memory state | **Does not offer the same tunable memory cost** as Argon2id/scrypt | Common in legacy systems; many implementations process only up to the **first 72 bytes** of a password |
| **PBKDF2** | Repeats a pseudorandom function/HMAC many times according to iteration count | Primarily **CPU-intensive**, not designed for large-capacity memory hardness | Useful when compatibility/compliance requirements apply; iteration count must be measured and raised when needed |

**Argon2id** is usually a sensible choice for new applications because it combines memory cost with an access pattern designed to balance side-channel considerations and guessing resistance. Argon2 has three variants:

- **Argon2d:** uses data-dependent memory accesses; involves side-channel trade-offs that must be considered.
- **Argon2i:** uses data-independent access patterns to reduce certain risks of leaking information through access patterns.
- **Argon2id:** a hybrid approach aiming to balance the above properties in the password hashing context.

When storing and verifying passwords on a server, **Argon2id** should be preferred in suitable environments rather than picking another variant just because a benchmark is faster. Do not implement the algorithm from scratch.

Scrypt is also memory-hard, though its parameters and implementations differ from Argon2id. Bcrypt and PBKDF2 still have a place in existing systems or where compatibility is required, but one must not describe **merely raising their cost as equivalent to increasing Argon2id RAM**.

## 6. What do memory hardness parameters control?

### 6.1. Argon2id: memory cost, time cost, parallelism

An Argon2id configuration typically includes:

| Parameter | Common name | Effect |
| --- | --- | --- |
| **Memory** | `m` or `memory_cost` | Total working memory for a single computation, usually measured in **KiB** in APIs; heavily impacts RAM and concurrency |
| **Time** | `t` or `time_cost` | Number of passes over the memory region, increasing computational work and latency |
| **Parallelism** | `p` or `parallelism` | Number of logical lanes/threads supported by the computation; changes CPU core and bandwidth usage |
| **Output** | `hash_len` | Length of the derived output; should not be used as a substitute for tuning memory/time cost |
| **Salt** | `salt` | Unique random value per record; **not** counted as a secret or as memory-hard RAM |

Note: `memory_cost` generally specifies the **total memory of one Argon2id computation**, rather than automatically multiplying by `parallelism`. Increasing `p` does not mean allocated memory becomes `m × p`; the actual effect on speed, threads, and bandwidth must be measured for the specific library/infrastructure.

Example of **an illustrative parameter set**, not a universally right default for all systems:

```text
algorithm     = Argon2id
memory_cost   = 65536 KiB  # 64 MiB per hash
time_cost     = 3
parallelism   = 1
salt          = uniquely generated per record by the library
```

With such a configuration, each computation may require roughly 64 MiB of working memory; latency depends on CPU, RAM, bandwidth, library, and concurrent requests. Values must be evaluated on the real system before production use, and reviewed when hardware or threat models change.

### 6.2. scrypt: `N`, `r`, and `p`

In scrypt, `N` is the cost parameter (typically a valid power of 2 per implementation), `r` is the relative block size, and `p` relates to the degree of parallel work. The primary memory estimate for a single ROMix unit is typically:

\[
M \approx 128 \times N \times r\ \text{bytes}.
\]

With `N = 2^{14} = 16384` and `r = 8`:

\[
M \approx 128\times 16384\times 8
=16\,777\,216\ \text{bytes}\approx 16\ \text{MiB}.
\]

This is an **estimate of the main working set**, not the exact peak RAM of every library. `p` increases total work and may increase concurrent resource usage depending on implementation; one must not assume every `p` configuration scales instantaneous memory identically. Check API parameter bounds and run real benchmarks.

### 6.3. bcrypt and PBKDF2 lack an equivalent RAM knob

In **bcrypt**, raising the cost substantially increases CPU work, typically exponentially with cost, but does not allocate a large configurable working memory like Argon2id's `memory_cost`. Furthermore, some implementations truncate input at the **first 72 bytes**; with Unicode, byte count differs from visible character count. Do not silently truncate passwords or add arbitrary pre-hashing steps without proper design and verification.

In **PBKDF2**, the primary parameter is the iteration count of the pseudorandom function; the algorithm does not use an independently tunable large memory region. Iterations can be set high enough to raise computational cost, but that should not be equated with achieving memory hardness comparable to scrypt/Argon2id.

## 7. Measuring and selecting configuration: protecting legitimate users too

A password hashing system must satisfy two requirements simultaneously:

1. Each offline attempt by an attacker should be as resource-intensive as possible within a reasonable operational budget.
2. Registration, login, and password change/reset must still meet expected response times and concurrent load, even under abusive traffic.

### 7.1. Do not measure only a single hash

Latency and load should be measured under **representative production conditions**, including:

- Machine type, CPU, RAM, container architecture, memory limits, CPU quota, and bandwidth capacity.
- Concurrent login/password-reset requests during peak hours and during bot traffic.
- Median latency and tail percentiles such as p95/p99, CPU/RAM usage, queue wait time, allocation errors, and OOMs.
- Cases where many accounts hold legacy records with different parameters and require hash upgrades at login.
- Load increases when changing `m`, `t`, or `p`, along with impact on services sharing resources.

**Concurrent RAM limit** can be initially estimated as:

\[
M_{\text{concurrent}} \approx C \times M_{\text{per hash}} + M_{\text{overhead}},
\]

where `C` is the number of active verifications running simultaneously. For example, with `C = 100` and each Argon2id call consuming about 64 MiB of working memory, those regions alone require around **6.25 GiB**. This excludes the application, connections, caches, runtime, and other overhead.

The figure above reflects only **working-set capacity**, not throughput: 100 verifications may also contend for CPU and memory bandwidth, making latency significantly higher than 100 isolated runs.

### 7.2. Practical tuning workflow

1. **Choose the algorithm:** prefer Argon2id when the environment and libraries allow; choose scrypt or another KDF when there are clear technical, compatibility, or compliance reasons.
2. **Define the budget:** choose a latency limit suitable for user experience and a RAM/CPU budget based on expected concurrency, leaving headroom for traffic spikes.
3. **Start from recommended configurations of the library/applicable standard**, then benchmark on real hardware; avoid copying numbers from blog posts without testing.
4. **Increase cost carefully:** consider memory, passes, and parallelism to raise attack cost; every change must be measured under representative load.
5. **Limit concurrency and prevent abuse:** ensure active KDF operations cannot exhaust RAM; apply rate limiting, bounded queues, quotas, access controls, and monitoring.
6. **Store metadata and plan upgrades:** records must carry algorithm, version, salt, and parameters to verify legacy hashes; upgrade when the user enters a valid password or require a reset if needed.

There is no infinite "more RAM is always better" setting. Increasing `memory_cost` beyond system capacity can cause denial of service; rejecting legitimate logins due to OOM **is not a security success**.

## 8. Python example: Argon2id with configurable memory cost

This example uses the `argon2-cffi` library to illustrate the relationship between **memory cost**, generating uniquely salted hash records, and verification. The parameters are only **inputs for experimentation**, not a configuration to deploy everywhere without measurement:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB per computation
    parallelism=1,
    type=Type.ID,        # Argon2id
)


def create_password_record(raw_password: str) -> str:
    # The library generates a unique random salt and encodes metadata into the string.
    return hasher.hash(raw_password)


def verify_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False


def needs_upgrade(encoded_hash: str) -> bool:
    # Compare stored parameters against the current configuration.
    return hasher.check_needs_rehash(encoded_hash)


# Local test example; do not put real passwords in code or logs.
record = create_password_record("demo-only-use-a-unique-password")
assert verify_password(record, "demo-only-use-a-unique-password")
assert not verify_password(record, "wrong-candidate")
```

`PasswordHasher.hash()` generates a new salt when creating a record, while `verify()` reads the salt and parameters from the stored string. **Never generate a new salt during verification**, because the same password with a different salt produces a different output.

In a real system, you must handle out-of-memory/resource errors, corrupted records, incompatible libraries, and concurrent update behavior. Do not treat `assert` statements in sample code as a complete service test. When a legacy record needs upgrading, only rehash **from the valid password the user just entered and verified**, generating a new salt and safely updating the stored data; you cannot "transform" an old hash into a new-cost hash of the original password without the valid plaintext.

To time a single run in a test environment, you can use the following snippet; this must be repeated under representative concurrent load while separately tracking CPU/RAM:

```python
from time import perf_counter

start = perf_counter()
encoded_hash = hasher.hash("representative-test-only-password")
elapsed_ms = (perf_counter() - start) * 1000

# Log only latency and technical status, never passwords or hashes.
# Record elapsed_ms to a safe internal metric if needed.
```

Benchmarking with a single isolated hash does not simulate contended memory bandwidth or bot traffic. Full evaluation must use a controlled test environment and avoid overloading production.

## 9. Memory hardness does not replace other controls

A memory-hard KDF raises the cost of **hash guessing**, but other account-takeover vectors do not depend on computing hashes offline:

| Risk | How does memory hardness help? | What else is needed? |
| --- | --- | --- |
| **Leaked hashes and salts** | Raises candidate-testing cost, especially at parallel scale | Hard-to-guess/unique passwords, per-record salts, proper KDF tuning, data governance |
| **Weak, common passwords** | Each attempt costs more, but the password may still be guessed early | Common/breached password checks, password manager support, random passphrases |
| **Credential stuffing** | Almost never blocks logging in with an already known password | Unique password per account, MFA/passkeys, anomaly detection |
| **Phishing or malware** | Does not protect plaintext stolen before or during login | Phishing-resistant authentication, endpoint protection, and recovery controls |
| **Online brute-force login** | Each verification costs more for the server as well | Rate limiting, concurrency limits, bot detection, resource quotas |
| **Session/token compromise** | Does not stop an attacker holding a token from using the session | Cookie/token protection, session limits, and revocation capability |
| **Compromised application** | May not protect passwords entered into an already compromised app | Access control, input-path protection, secret management, monitoring, and response |

**Salt and pepper differ from memory hardness:** a salt is a **non-secret** random value, generated with a cryptographically secure random number generator (CSPRNG) and unique to each record, preventing computation reuse and precomputed hash tables. A pepper is an additional server-side secret **if used in an appropriate design**, not a replacement for a salt/KDF; if a pepper is leaked, an attacker can regain their advantage in testing candidates. Memory hardness tunes **the cost per attempt**, without turning a salt into a secret or replacing pepper protection.

Memory hardness is also not the same as **password encryption**. Encryption has a decryption key that allows recovering the original data; password hashing serves to **verify a candidate** without storing a mechanism to recover the plaintext. For passwords, a password KDF is required—not AES to store and decrypt on login.

## 10. Operational scenario: increasing memory cost overloads the service

A service is running Argon2id with a working memory of about **32 MiB** per verification. The engineering team wants to raise it to **128 MiB** to make offline guessing more expensive. On a single machine, verification latency increases only moderately. However, during peak hours there are **80 concurrent verification requests**.

Considering the working set alone (excluding overhead):

| Memory per attempt | 80 concurrent attempts | Implication |
| --- | --- | --- |
| 32 MiB | 2.5 GiB | May fit within the RAM budget of some setups |
| 64 MiB | 5 GiB | Doubles working-set memory footprint |
| 128 MiB | 10 GiB | Risks exceeding container limits or causing severe RAM contention |

**Problem:** looking only at single-hash latency hides RAM demand under high load. If the server has limited available memory, raising memory cost too aggressively can cause legitimate verifications to fail, slow down the entire service, or be abused to trigger denial of service.

**Remediation approach:**

1. Measure p95/p99 latency, RAM/CPU, and bandwidth under representative concurrent login load.
2. Cap the number of KDF operations running simultaneously; use bounded queues, rate limiting, and abuse controls to prevent attackers from forcing excessive RAM allocation.
3. Choose parameters within the real resource budget; if higher cost is needed, consider scaling system capacity, adjusting concurrency strategies, or tuning memory and passes.
4. Store parameters with each record. When changing policy, detect legacy hashes and perform a **valid rehash** using the new parameters when the user logs in, or trigger a reset where needed.
5. Monitor verification failures and OOMs post-deployment, with a mitigation plan that does not silently downgrade record security.

**There is no "128 MiB is always better than 64 MiB" rule independent of load and environment.** The goal is to raise offline attack cost while maintaining safe, stable availability.

## 11. Common misconceptions

**"Memory-hard simply means using a lot of RAM."** Not sufficient. Memory hardness lies in the computation structure and **the penalty incurred when trying to save RAM**, not merely allocating memory.

**"GPUs cannot run Argon2id or scrypt."** False. GPUs and specialized hardware can still compute those algorithms; the goal is to make parallel attempts pay higher memory, bandwidth, and time costs.

**"Equal verify time on CPU means equal strength."** False. Memory structure, parallelism, and optimization potential on GPUs/ASICs can differ.

**"Just maximize Argon2id memory cost."** Doing so can exhaust application RAM when many users log in and create a denial-of-service risk. It must be measured under real load.

**"A 128-bit salt means the password has 128 extra bits of entropy."** False. Salts are stored publicly and add nothing to the password's intrinsic unpredictability; they prevent reusing guessing effort across records.

**"Bcrypt can be given a high cost so it has the same memory hardness as Argon2id."** Inaccurate. Bcrypt increases CPU work with a different memory model; it has no parameter to allocate a large working set comparable to Argon2id's `memory_cost`.

**"Stronger password hashes mean login rate limits are unnecessary."** False. Online guessing can still occur, and an expensive KDF can cause self-inflicted resource exhaustion without abuse controls.

## 12. Checklist and self-check questions

### Password KDF selection checklist

- [ ] Distinguished **offline guessing** on a dump from **online guessing** against an endpoint?
- [ ] Does the algorithm have cost properties aligned with the goal, especially memory hardness when choosing Argon2id/scrypt?
- [ ] Do you understand `m/t/p` for Argon2id or `N/r/p` for scrypt? Are you using a maintained library instead of a custom implementation?
- [ ] Have you measured latency, RAM, CPU, bandwidth, and OOM behavior when many verifications run concurrently?
- [ ] Are there KDF concurrency controls, rate limiting, abuse detection, and queue-handling policies?
- [ ] Does each record use a unique random salt; are algorithm, version, and parameter metadata stored for verification and upgrades?
- [ ] Does the system support long, unique passwords, avoid silent truncation, avoid logging plaintext, and protect transport with TLS?
- [ ] Is there a plan for rehashing, handling legacy hashes, MFA/passkeys, and responding if the hash database is leaked?

### Self-check questions

1. Why is allocating a large RAM buffer and never using it not enough to call a computation memory-hard?
2. Why can a GPU with many compute cores hit bottlenecks when running large batches of KDF calls requiring independent RAM regions?
3. Distinguish increasing **PBKDF2 iteration count** from increasing **Argon2id memory cost**. How do the two approaches change attack costs?
4. With `memory_cost = 65536 KiB`, roughly how many MiB does one Argon2id run use? If 100 run concurrently, roughly how many GiB are needed just for working memory?
5. In scrypt, what resource does the formula `128 × N × r` estimate? Why must it not be treated as the exact peak RAM of every library?
6. If a common password is stored with high-memory Argon2id while a long random password is stored with weak parameters, why can't security be judged by algorithm name alone?
7. Why are per-record salts, login rate limits, and MFA/passkeys still required even when using a memory-hard password KDF?

**Takeaway:** memory hardness forces **reducing memory to increase parallel attempts** to pay an extra cost, making offline guessing attacks more expensive across many hardware models. Argon2id and scrypt provide tunable memory costs; bcrypt and PBKDF2 primarily rely on other computational cost mechanisms. Real-world protection comes from **hard-to-guess, unique passwords + per-record salts + tuned KDF/parameters + login flow protection**, along with a plan to upgrade hashes as hardware capabilities or system needs evolve.
