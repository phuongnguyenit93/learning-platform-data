# Cost Parameter

When storing passwords with a dedicated algorithm, a system must not only choose the algorithm name but also **configure the cost of each hash computation and verification**. A cost that is too low allows an attacker with a copy of the database to test huge numbers of passwords offline; a cost that is too high makes application logins slow, consumes CPU or memory, and can even make the system vulnerable to overload. What are values like `m=65536,t=3,p=1`, `cost=12`, or `iterations=600000`, and how should they be chosen?

The lesson **"Cost parameter"** belongs to the **Work factor** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module scope covers protecting passwords against offline guessing attacks, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salt usage, cost tuning, hash upgrades, and login flow protection. This lesson focuses on how to read, choose, measure, and manage **cost parameters** to balance security and operational capacity.

## 1. What Is a Cost Parameter?

A **cost parameter** is a configuration value that specifies the resources a password hashing algorithm or password-based KDF uses for a single computation. Depending on the algorithm, those resources can be:

- **CPU time and operations:** more iterations or more processing passes.
- **Memory (RAM):** holding and accessing a sufficiently large memory region during computation, making some ways of accelerating password guessing with specialized hardware more difficult.
- **Parallelism:** the number of processing lanes/threads or how work is split, affecting both runtime and resource demand.

The overall setting is commonly called the **work factor**. Some algorithms have one dominant parameter, while others have multiple parameters that cannot be collapsed into a single number.

```mermaid
flowchart LR
    P[User password] --> KDF[Password hashing: algorithm + salt + cost]
    S[Unique salt per hash] --> KDF
    C[Cost parameters] --> KDF
    KDF --> V[Password verifier stored in DB]
    V --> A[Entity with a copy of the verifier]
    A --> G[Offline password guessing]
    G -->|Each candidate must run KDF| KDF2[Consumes resources according to cost]
```

**Cost does not give a password extra entropy.** A uniformly chosen six-digit PIN still has one million possibilities regardless of whether Argon2id or PBKDF2 is used. Cost only changes the **cost per guess**. A unique random salt per hash reduces the ability to share precomputed results across accounts, but a salt does not make the underlying password harder to guess either.

### Why Is Single-Pass SHA-256 Not Enough?

SHA-256 and SHA-512 are cryptographic hash functions **designed to run fast**. Storing `SHA-256(password)`, even when manually adding a salt, does not provide a tunable work factor like a dedicated password hasher. An attacker with an exposed hash can test candidates on their own without calling the login API.

For passwords, you need an algorithm built specifically for storing password verifiers such as **Argon2id, scrypt, bcrypt, or PBKDF2** with an appropriate salt and parameters. Encrypting passwords with a decryptable key does not replace password hashing either: the authentication system only needs to **verify correctness**, not recover the old password.

## 2. What Do Cost Parameters Mean for Each Algorithm?

| Algorithm | Common cost parameters | Primary effect | Common pitfalls |
| --- | --- | --- | --- |
| **Argon2id** | `m` (memory), `t` (passes), `p` (parallelism) | Tunable memory and computational cost | `m` is usually in **KiB**; `p` does not mean using `p × m` RAM |
| **bcrypt** | `cost` (work factor, also called `rounds` in some APIs) | Computational cost scales as a power of two | Increasing cost by 1 typically nearly **doubles** work, not linearly |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | Tunes memory and computational cost | `N` usually must be a power of 2; `p` plays a different role than Argon2id's `p` |
| **PBKDF2** | `iterations` count, PRF choice such as HMAC-SHA-256 | Increases number of PRF evaluations | Lacks a large memory parameter comparable to Argon2id or scrypt |

These parameters **do not share the same unit of measurement**. You cannot conclude "bcrypt cost 12 is stronger than Argon2id t=3" or "PBKDF2 600,000 iterations equals scrypt N=16,384" from the numbers alone. Comparing them requires specifying the attack type, hardware, algorithm, full configuration, and legitimate load level.

### 2.1. Argon2id: `m`, `t`, and `p`

An Argon2id verifier typically takes the following PHC format (this is a **format template**; placeholder fields are not usable hashes):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
              │       │   │
              │       │   └─ p: lanes / parallelism
              │       └───── t: number of passes
              └───────────── m: memory size in KiB
```

- **`m` / memory cost:** size of the memory region for one execution, usually expressed in KiB. For example, `m=65536` means roughly **64 MiB** of working memory, excluding process and library overhead.
- **`t` / time cost:** number of processing passes over the memory region. Increasing `t` usually increases runtime and operations, though the actual time ratio depends on hardware and implementation.
- **`p` / parallelism:** parallelism of the computation. Increasing `p` can change CPU scheduling and latency; it is not a simple multiplier on total `m`. A single Argon2id call still uses the total memory configured by `m`, plus implementation overhead.

Argon2id is typically the preferred choice for **new systems** when libraries and infrastructure support it properly. To raise attack cost, do not increase `t` alone while ignoring memory. A large memory footprint makes massively scaling parallel guesses harder across many hardware models; however, specific targets must still be evaluated using current recommendations and benchmarks.

**Operational note:** two servers with identical `m, t, p` can exhibit different latencies. The `p` parameter also affects execution thread occupancy. Measure both **single-verification latency** and **throughput and RAM when many verifications run concurrently**.

### 2.2. bcrypt: Power-of-Two Cost Scaling

A bcrypt verifier typically contains the version and work factor at the start of the string:

```text
$2b$12$<encoded-bcrypt-salt-and-hash>
    └─ cost = 12
```

A useful approximation is that core work scales proportionally with **`2^cost`**. Therefore:

| bcrypt cost | Relative work compared to cost 10 |
| ---: | ---: |
| 10 | `1×` |
| 11 | `2×` |
| 12 | `4×` |
| 13 | `8×` |
| 14 | `16×` |

This is a **theoretical work ratio**, not measured milliseconds or a guarantee that every library runs at that exact ratio. Bcrypt commonly has a **72-byte** input limit (different from 72 Unicode characters); understand how your library handles long passwords and strictly avoid silent truncation.

Do not casually call `rounds=12` "12 processing rounds" as in PBKDF2. In many bcrypt APIs, `rounds` is the cost exponent; variable naming easily causes confusion.

### 2.3. scrypt: `N`, `r`, and `p`

With scrypt, the parameters are typically:

- **`N`:** CPU/memory cost, usually a power of two greater than 1.
- **`r`:** *block size* parameter, affecting the memory footprint of the computation.
- **`p`:** parallelization/work-organization parameter, increasing total computational work according to the configuration.

A common estimate for the primary memory used by a single scrypt invocation is:

```text
Primary RAM (bytes) ≈ 128 × N × r

Illustrative example:
N = 2^15 = 32768, r = 8
Primary RAM ≈ 128 × 32768 × 8 = 33,554,432 bytes ≈ 32 MiB
```

This is an **estimate for the primary memory portion**, excluding overhead, buffers, and library execution strategies. `p` affects total work and can affect actual memory when a library executes branches in parallel. Never treat this estimation formula as an absolute RAM ceiling in production.

### 2.4. PBKDF2: Iteration Count and PRF

PBKDF2 iterates a *pseudorandom function* (PRF), commonly **HMAC-SHA-256**, to derive an output from the password and salt. With the same PRF, output length, and execution platform, increasing `iterations` generally scales computation time roughly linearly.

```text
PBKDF2-HMAC-SHA-256:
password + salt + iterations + dkLen -> derived key

300,000 iterations  -> 1× baseline
600,000 iterations  -> nearly 2× PRF work
900,000 iterations  -> nearly 3× PRF work
```

These values are **only to explain scaling**, not current deployment recommendations. The iteration count must be chosen based on up-to-date standards/guidance, compatibility or compliance requirements, and real measurements. Changing the PRF, derived key length, or execution platform can invalidate simple comparisons.

PBKDF2 may be required in environments with specific standardization mandates. However, because its cost is primarily computational, GPU/ASIC guessing resistance differs from Argon2id and scrypt. "More iterations" does not equate to "the same resistance against guessing on specialized hardware."

## 3. How Does Cost Change Offline Guessing Effectiveness?

Suppose a copy of the user table is exposed containing **hashes, salts, algorithm names, and parameters**. An attacker can pick a candidate password, re-run the algorithm with the stored salt and cost, and compare results. Because all trials happen on their hardware, **rate limiting at the login API cannot directly stop them**.

Conceptual relationship:

```text
Fixed guessing budget:
  cost per guess increases  ->  number of testable candidates usually decreases

Password chosen randomly and uniformly from N possibilities:
  testing q distinct candidates -> probability of guessing correctly = min(q / N, 1)
```

However, you cannot compute real attack speed simply by taking latency on **one server CPU** and multiplying by seconds. An attacker can use many machines, GPUs, or other hardware; parallel efficiency, RAM capacity, memory bandwidth, and energy costs also matter. For user-chosen passwords, common candidates are tried first, so success probability is not simply `q/N`.

**Therefore, cost helps when a password is not already guessed within the first few candidates.** A resource-intensive algorithm cannot compensate for an overly common password, a password reused elsewhere, or a plaintext password already sitting in logs.

## 4. Is the Highest Cost Always the Best Choice?

**No.** The server must run the algorithm when users register, log in, change, and reset passwords. The higher the cost, the longer or more heavily each legitimate request consumes resources. Allowing unbounded concurrent verifications can stall the system even when using a strong algorithm.

Example of a **memory budget**: suppose each Argon2id invocation is configured for about 64 MiB of primary RAM. If 200 verifications run concurrently, working memory alone is roughly:

```text
200 × 64 MiB = 12,800 MiB ≈ 12.5 GiB
```

This excludes the web server, runtime, connection pools, queues, library auxiliary memory, and other processes. This example does not claim every application will actually see 200 concurrent hashes; it shows that **the number of simultaneously accepted requests is an operational security parameter**, especially with memory-hard KDFs.

A practical configuration must balance at the same time:

| Factor | Question to answer |
| --- | --- |
| **Login latency** | How long will a legitimate user wait at p50, p95, and p99? |
| **Actual throughput** | How many verifications/sec can each instance handle as load rises? |
| **Peak RAM and CPU** | Can parallel hashes exceed container or host limits? |
| **Offline guessing resistance** | Are parameters large enough per current guidance and threat model? |
| **Availability** | During a spike of failed logins, can the system preserve resources for legitimate traffic? |
| **Cross-platform deployment** | Do all nodes, libraries, and versions verify each other's verifiers accurately? |
| **Upgradability** | Are algorithm/version/cost stored and is rehashing supported without locking users out? |

There is no single optimal millisecond target for all products. An app on small servers with tight RAM limits differs from a distributed service on dedicated hardware; compliance requirements can also restrict algorithm choices. If there is a **login SLO** (such as an end-to-end latency goal), budget must be reserved for network, DB, MFA, application logic, and password verification, rather than spending all of it on the KDF.

## 5. A Verifiable Process for Choosing Cost

### Step 1 — Identify Algorithm and Constraints

Prefer a maintained password hashing algorithm that fits organizational requirements. **Argon2id** is usually preferred for new systems; **scrypt** is a memory-hard alternative; **bcrypt** and **PBKDF2** must be configured properly and are sometimes maintained for compatibility or compliance.

Document the library version, CPU architecture, memory limit per instance, expected login rate, password reset/change rate, and latency requirements. Take starting parameter levels from **up-to-date recommended guidance**, not from illustrative numbers in this article.

### Step 2 — Measure Hash and Verify Separately on Real Hardware

Measure **hash creation** during registration/password change and **verify** during login. Test on the exact machine type, container, library build, and configuration closest to production. Run multiple measurements after warming up the process to observe variance. Use test data and never write real passwords to logs.

For Argon2id or scrypt, also measure memory usage; for bcrypt and PBKDF2, measure CPU, throughput, and latency. Taking only a single measurement can miss jitter from CPU throttling, GC, resource contention, and background load.

### Step 3 — Test Concurrent Load and Bound Resources

Single-request benchmarks are **not enough**. Gradually increase concurrency and observe p50/p95/p99, CPU, memory, rejected requests, timeouts, and queue depth. With memory-hard algorithms, the number of **in-flight** hashes must be bounded according to real RAM.

Pre-calculate a rough total cap from:

```text
Available RAM for hashing
-------------------------  ≈ max concurrent hashes by RAM
   RAM per hash
```

This is only a **preliminary resource bound**; there are also CPU, memory bandwidth, overhead, and other application components. In practice, leave a safety margin, bound workers/queues, and test scenarios with many consecutive failed requests.

### Step 4 — Select Configuration and Monitor Post-Deployment

Choose a configuration that meets security requirements while remaining within measured latency and resource limits. Monitor metrics such as verify duration, CPU, RAM, OOMs, timeout rate, failed login rate, and hash upgrade count. Re-benchmark when infrastructure changes or traffic grows; consider **raising the cost** as hardware and security guidance evolve.

```mermaid
flowchart TD
    A[Choose algorithm and constraints] --> B[Consult current recommendations]
    B --> C[Select candidate cost sets]
    C --> D[Benchmark hash and verify]
    D --> E[Test concurrent load and RAM limits]
    E --> F{Meets security, latency, and resource requirements?}
    F -->|Not yet| G[Adjust cost or infrastructure capacity]
    G --> C
    F -->|Yes| H[Deploy, monitor, and plan rehash]
```

## 6. Hands-on Measurement of Argon2id Cost in Python

The example below uses the `argon2-cffi` library to test two **illustrative** configurations, create hashes, verify them, and print measured latencies using `time.perf_counter()`. No millisecond figures are hardcoded because they depend on the host machine. **This is a single-threaded measurement example** and does not replace concurrent load testing or production parameter evaluation.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher

SAMPLE_PASSWORD = "example-only-randomized-password"

# memory_cost is in KiB. This is a LAB configuration set for comparison,
# NOT a fixed recommendation for production.
CONFIGS = [
    {"name": "A", "memory_cost": 32768, "time_cost": 2, "parallelism": 1},
    {"name": "B", "memory_cost": 65536, "time_cost": 3, "parallelism": 1},
]


def percentile_nearest_rank(samples, fraction):
    ordered = sorted(samples)
    index = max(0, min(len(ordered) - 1, int((len(ordered) * fraction) + 0.999999) - 1))
    return ordered[index]


for cfg in CONFIGS:
    ph = PasswordHasher(
        memory_cost=cfg["memory_cost"],
        time_cost=cfg["time_cost"],
        parallelism=cfg["parallelism"],
        hash_len=32,
        salt_len=16,
    )
    make_ms = []
    verify_ms = []

    # Small sample count to illustrate measurement; real load statistics need more samples.
    for _ in range(8):
        begin = perf_counter()
        verifier = ph.hash(SAMPLE_PASSWORD)
        make_ms.append((perf_counter() - begin) * 1000)

        begin = perf_counter()
        verified = ph.verify(verifier, SAMPLE_PASSWORD)
        verify_ms.append((perf_counter() - begin) * 1000)
        assert verified is True

    print(
        cfg["name"],
        "create_median_ms=", round(median(make_ms), 1),
        "verify_median_ms=", round(median(verify_ms), 1),
        "verify_p95_rough_ms=", round(percentile_nearest_rank(verify_ms, 0.95), 1),
    )
```

In this example, measuring p95 with eight samples is only a **statistical illustration**, insufficient for publishing an SLO. In practice you need many samples, warm/cold machine tests, CPU and RAM contention testing, OOM frequency monitoring, and capacity evaluation under failed logins. When recording telemetry, log only **timings and resource metrics**, never passwords or raw verifier strings.

**Do not take the A/B time ratio and conclude that offline attack speed follows the exact same ratio.** Attackers may use different hardware and multi-target optimizations. Benchmarks help understand legitimate system capacity; offline risk modeling must also consider the attacker's hardware strength.

## 7. Where Is Cost Stored and When Should It Be Upgraded?

**Cost must be stored with the password verifier**, or encoded in an unambiguous referenced data structure. The library needs to know the exact algorithm, version, salt, and parameters used to generate the legacy hash, because changing the cost without recomputing the hash will cause verification to fail.

For example, Argon2id stores all metadata in **a single PHC string**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
```

With bcrypt, the cost usually sits inside the **modular crypt** string such as `$2b$12$...`. With PBKDF2 or scrypt, storage format is determined by the library and application; it must retain the PRF, iteration count/parameters, salt, version, and hash. Salt and cost **do not need to be kept secret**. Read access to verifiers as a whole should be restricted because if stolen, an attacker has the material needed for offline guessing.

### Rehashing When a User Logs In Successfully

When updating cost, accounts storing older hashes must still be able to log in. Typical migration flow:

1. Read the verifier and use the **old parameters recorded in the verifier** to verify the submitted password.
2. If wrong, return a generic message and apply login controls; never generate a new hash from an unverified password.
3. If correct, check whether the algorithm/version/cost needs an upgrade.
4. When needed, create a **new** verifier from the just-verified password with a fresh random salt and the current cost.
5. Save the replacement using a conditional update or transaction so it does not overwrite another concurrent password change.

```text
saved = database.get_verifier(user_id)
ok = password_hasher.verify(saved, password_input)

if not ok:
    return generic_login_failure()

if policy.needs_rehash(saved):
    fresh = password_hasher.hash(password_input)  # new salt, new cost
    database.compare_and_swap_verifier(user_id, old=saved, new=fresh)

continue_authentication_and_establish_session()
```

This is **pseudocode**; `verify`, `needs_rehash` APIs, and exception handling vary by library. Avoid revealing account existence through errors or processing times, and bound expensive KDF calls with appropriate controls.

**You cannot change an old hash's cost simply by editing metadata fields.** Without the original password, generating a verifier at the new cost usually requires waiting for successful user verification or requiring a password reset through a valid recovery channel. Accounts that have not logged in for a long time need a clear migration policy.

### Multi-Version and Multi-Node Deployments

When a system has multiple instances, ensure every instance understands verifiers created by all supported versions. If one node starts producing hashes at a new cost while another node cannot verify the new format yet, users will experience sporadic login failures.

A safe rollout typically **deploys the ability to read/verify the new format first**, then enables the policy to write new hashes and monitors the conversion rate. Do not store cost as a single global variable and reapply it to all legacy hashes: each **verifier's own metadata** describes how to verify it accurately.

## 8. Cost and Online Attack Controls Are Two Distinct Defense Layers

An **offline** attack does not pass through rate limiting. Once hashes are exposed, raising cost increases the resources an attacker must spend per guess. Conversely, an **online** attack via the login screen is subject to server-side controls.

However, a resource-intensive KDF can itself be abused by an online attacker: sending many login requests to force the server to hash continuously and exhaust CPU/RAM. Therefore, the application needs to:

- Rate-limit attempts and detect anomalous behavior contextually; apply MFA or phishing-resistant authentication where appropriate.
- Set resource/queue limits for hashing tasks, monitor timeouts, and establish backpressure under overload.
- Design generic error messages and handle nonexistent accounts carefully to reduce information leakage and observable timing differences.
- Protect account creation, password change, password reset, and other endpoints that also invoke the KDF—not just the login endpoint.
- Never allow clients to pick arbitrary work factors or supply KDF parameters exceeding server limits; a malformed verifier parser or tampered metadata can trigger abnormal resource consumption.
- Avoid storing plaintext passwords in DBs, logs, tracing, or backups; protect verifier records with least-privilege access.

**Never automatically lower cost during peak hours without a clear security design and policy.** Lowering cost weakens new verifiers. Under overload, operational remedies typically involve concurrency limits, queuing, infrastructure scaling, or controlled deployment changes; afterward, re-evaluate parameters based on benchmarks.

## 9. Common Mistakes with Cost Parameters

| Misconception | Why is it wrong? | Right approach |
| --- | --- | --- |
| "Argon2id `t=3` equals bcrypt `cost=3`" | The two algorithms have different cost meanings | Read each algorithm's specification and evaluate the full configuration |
| "`m=65536` means 65,536 bytes" | Many Argon2 APIs use **KiB** | Verify units, convert to MiB, and calculate concurrency capacity |
| "Argon2id `p=4` means four times the RAM" | Total memory cost does not simply multiply by p | Measure latency, RAM, and CPU usage for the specific implementation |
| "Raising bcrypt cost 12 to 13 increases work by ~8%" | Core work roughly doubles | Understand power-of-two scaling and benchmark |
| "High-iteration PBKDF2 equals high-memory scrypt" | CPU and RAM costs have different characteristics | Evaluate threat model and hardware |
| "Pick the largest cost a machine can run for one verify" | Ignores concurrent requests and DoS risk | Load-test, bound queues, and keep a resource safety margin |
| "Changing cost parameters in the DB upgrades the hash" | The hash no longer matches the new parameters | Verify with the old config, then rehash from a valid password |
| "More salt bits raise the cost" | Salt does not alter the work factor | Use a unique random salt **and** dedicated cost parameters |
| "MFA is enabled so high cost isn't needed" | MFA does not slow offline hash guessing | Combine password hashing with MFA/rate limiting |
| "One server ms metric tells exact cracking time" | Hardware, parallelism, and password distributions differ | Treat it as system capacity measurement, not an attack forecast |

## 10. Practical Scenarios

**Scenario A — A new application using Argon2id.** The development team tests `m=32768,t=2,p=1` and `m=65536,t=3,p=1`. The second configuration requires more resources, yet **it cannot be selected conclusively** before checking concurrent verifications, available RAM, end-to-end latency, and security guidance. Both must be measured under load and decided against real budgets.

**Scenario B — An existing system using bcrypt cost 10.** After load testing and risk assessment, the organization wants to raise cost to 12. Core work complexity increases roughly **4x**, not by 2 processing loops. When users log in successfully, the system can create cost 12 verifiers with new salts. Cost 10 hashes must still be verified at cost 10 during the transition.

**Scenario C — Long-established PBKDF2.** A colleague proposes increasing from 300,000 to 600,000 iterations. If the PRF and output length stay the same, work generally increases roughly **2x**, but that does not mean PBKDF2 now matches an arbitrary Argon2id configuration in GPU resistance. Check standards/compliance requirements, current guidance, and operational resources.

**Scenario D — Tight RAM when scaling the service.** Each Argon2id call uses 64 MiB of primary memory; the system may have to handle hundreds of concurrent logins. A fast standalone verification does not guarantee resource-safe deployment. Bound concurrency, measure peak RAM, and size resources for anomalous login spikes.

**Scenario E — Wanting lower latency by switching to SHA-256.** This breaks offline guessing resistance. Instead of abandoning the password KDF, evaluate load distribution, bound queues, optimize non-KDF application code, scale infrastructure, and reconsider appropriate cost settings after testing.

## 11. Pre-Finalization Configuration Checklist

| Question | Evidence to have |
| --- | --- |
| Is the algorithm suited for password storage? | Dedicated library, maintained version, current guidance |
| Are exact units and effects of each cost known? | Configuration table explicitly listing `m/t/p`, `N/r/p`, `cost`, or `iterations` |
| Are salts generated and stored properly? | Unique random salt, library-managed or stored alongside verifier |
| Were hash and verify benchmarked on real hosts? | Multi-sample stats, p50/p95/p99, and documented benchmark setup |
| Were concurrent load and worst cases tested? | Peak CPU/RAM, queue depth, timeouts/OOMs, and safety margin |
| Is there a plan to reduce online DoS risk? | Rate limiting, worker limits, backpressure, anomaly monitoring |
| Are parameters managed for legacy hashes? | Verifier contains algorithm, version, salt, and cost used |
| Is there an upgrade path without losing accounts? | Verify old hash, check needs-rehash, update safely upon success |
| Was multi-node/multi-version compatibility checked? | Nodes can read old/new verifiers before changing write policy |
| Are verifiers and plaintext passwords protected? | DB/backups/logs permission-restricted; no plaintext password logging |

## 12. Key Takeaways

- **Cost parameters govern the resource level for each password hash creation or verification.** Higher cost generally makes offline guessing attacks more expensive, but does not add entropy to the original password.
- **Do not compare raw cost numbers across algorithms.** Argon2id has `m/t/p`, scrypt has `N/r/p`, bcrypt scales roughly as `2^cost`, and PBKDF2 depends on iteration count and PRF.
- **Security must go hand in hand with availability.** Measure on real infrastructure, test concurrent load, watch p95/p99, RAM/CPU, and bound hashing work.
- **Store cost with the verifier and maintain verification of legacy configurations.** After successful verification, compute a new hash with a fresh salt and current cost to upgrade gradually.
- **Cost is only one defense layer.** Combine it with hard-to-guess passwords, unique salts, breach minimization, rate limiting, MFA, and secure incident response procedures.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): algorithm selection, work factor tuning, salt, pepper, and rehashing.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): definitions of `m`, `t`, `p` parameters and Argon2 configuration considerations.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): meaning of `N`, `r`, `p` parameters and memory requirements.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, salt, iteration count, and derived key length.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): storing password verifiers, resisting offline guessing, and login flow requirements.
