# Choosing Password Hashing Cost Based on Hardware

## 1. Why Must the Work Factor Be Tied to Hardware?

In the **Work factor** chapter, the lesson **"Choosing Cost Based on Hardware"** addresses a critical operational decision: how **resource-intensive** to configure a password hashing algorithm so that it slows down password guessing from an exposed copy of hashes while still allowing legitimate users to log in with acceptable latency and stability.

This is a core topic of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module: storing and verifying passwords securely against offline guessing; distinguishing password hashing from general encryption; evaluating **Argon2id, bcrypt, scrypt, and PBKDF2**; using **salts**, tuning computational cost, upgrading hashes, and protecting the login flow.

There is no single "best work factor for every machine." Parameters depend on CPU, RAM capacity and bandwidth, concurrent login requests, VM/container type, scalability, latency requirements, library version, and compliance constraints. A configuration that runs smoothly on a development machine can overload the authentication system when many users log in or when an attacker sends requests in bulk.

After this lesson, learners can:

- Correctly state the meaning of each algorithm's cost and its impact on an offline attacker.
- Build a CPU/RAM budget and bound the number of concurrent password verifications.
- Measure performance on **production-representative hardware**, rather than picking parameters solely from documentation or personal-machine numbers.
- Decide parameters based on latency, throughput, load-handling, and protection targets.
- Roll out work factor changes in phases with verification and rollback capability.
- Design **rehashing** for legacy records while preserving compatibility and safety for the login flow.

## 2. What Threat Does the Work Factor Protect Against?

If a database containing password hashes is stolen, an attacker can test password candidates **offline** on their own hardware. They are not constrained by the application's rate limiting or CAPTCHA because they already hold the data needed to compute and compare results.

```mermaid
flowchart LR
    A["Attacker's candidate password"]
    B["KDF with stored salt and hash parameters"]
    C{"Digest matches?"}
    D["Try next candidate"]
    E["Can identify guessed password"]
    F["Work factor increases cost per guess"]

    A --> B --> C
    C -- "No" --> D --> A
    C -- "Yes" --> E
    F -. "Impacts time / memory" .-> B
```

The **work factor** is a configuration that deliberately increases computational cost for each candidate. The more operations or memory an attacker needs per check, the fewer guesses they can test within the same budget.

However, the same verification must also run when a **legitimate user** logs in, so security cost comes with a performance trade-off. Stronger hardware does not mean you should automatically crank all parameters to the maximum: resources must be reserved for the application, other services, and traffic spikes.

**Protection limits:** A strong KDF does not turn a very common password into a hard-to-guess secret and does not stop credential stuffing when an attacker **already knows the right password**. Therefore, systems still need protection against weak/breached passwords, MFA or passkeys, rate limiting, and session management.

## 3. Work Factors of Each Algorithm

Each algorithm expresses "cost" differently. You cannot directly compare bcrypt's `cost=12` with Argon2id's `time_cost=3` or 600,000 PBKDF2 iterations; they do not share the same unit, resource type, or relative speed across hardware.

| Algorithm | Primary tuning parameters | Impacted resources | Key takeaways |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | RAM, memory bandwidth, CPU, and latency | **Memory-hard**; `memory_cost` is the overall memory budget of a single computation as defined by the library, not multiplied directly by `parallelism` |
| **scrypt** | `N` (work factor), `r` (block size), `p` (parallelization) | Memory and CPU | Roughly, core memory scales with `128 × N × r` bytes per task; overhead and implementation behavior must be accounted for |
| **bcrypt** | `cost` / logarithmic work factor | Primarily CPU time | In bcrypt's cost model, increasing cost by one unit typically nearly doubles computational work |
| **PBKDF2** | Iteration count and PRF/HMAC variant | Primarily CPU time | Cost usually scales nearly linearly with iteration count; lacks memory-hard properties comparable to Argon2id/scrypt |

### 3.1. Argon2id: Three Distinct Tuning Knobs

- **`memory_cost`**: expected memory allocation for one hash. Some libraries like `argon2-cffi` use **KiB**; `memory_cost=65536` corresponds to **64 MiB**.
- **`time_cost`**: number of processing passes executed by the algorithm. Raising this parameter generally increases computation time, though the exact relationship depends on memory, parallelism, and device.
- **`parallelism`**: number of lanes / internal parallelism of the computation. It can affect the latency of a **single** hash, CPU usage, and RAM bandwidth. It is **not** the number of concurrent login requests permitted.

An example like `m=65536,t=3,p=1` is an **illustrative parameter set**, not a fixed configuration for every service. A server with many cores and fast RAM can produce different results from a small VM, even running the same library and parameters.

**Important note:** Argon2id's `memory_cost` represents the total memory used by one KDF instance in common APIs. Do not miscalculate "64 MiB × 4 lanes = 256 MiB" just because `p=4` is selected. Still, running **multiple KDF instances concurrently** truly scales total memory nearly linearly with the instance count, plus overhead.

### 3.2. scrypt: Controlling Both Memory Size and Parallelism

scrypt uses parameters `N`, `r`, and `p` with their own validity rules. The approximation **`128 × N × r` bytes** helps estimate a major memory component, but does not replace measuring actual RSS/peak memory of the library. The `p` parameter can increase computational work and resource demand depending on implementation; some APIs also have a `maxmem` cap.

Do not automatically treat scrypt's `N` as the same concept or unit as PBKDF2 iterations or bcrypt cost.

### 3.3. bcrypt: Cost Scales Rapidly with `cost`

bcrypt represents its work factor exponentially. Increasing `cost` by a single unit usually nearly doubles computation time on the same device and implementation, so a small change can noticeably affect login throughput.

Beyond cost, check the library's input limit: **many bcrypt implementations process at most 72 bytes of password**, not 72 characters. Avoid silent input truncation or changing Unicode encoding conventions during upgrades.

### 3.4. PBKDF2: Iteration Count and HMAC Type

PBKDF2 typically uses HMAC with a specific cryptographic hash function, such as HMAC-SHA-256. Higher iteration counts usually lead to longer verification times. It is a KDF used in environments requiring compatibility and certain validation scopes, though its memory-hard characteristics differ from Argon2id/scrypt.

If a system requires a validated algorithm or module, evaluate the **exact library, build, parameters, and validation scope**; using the name "PBKDF2" does not automatically satisfy every compliance obligation.

## 4. Performance Constraints to Identify Before Benchmarking

To choose hardware-appropriate costs, establish an **operational budget** first. At minimum, answer these questions:

| Constraint group | Question to answer | Examples of data to gather |
|---|---|---|
| **Latency** | How slow is login allowed to be under normal and peak conditions? | p50/p95/p99 of the full API, not just KDF time |
| **Throughput** | How many password verifications are needed per second? | Login counts, failed attempts, logins after session expiry |
| **Traffic spikes** | Does the system have hourly, daily, or campaign peaks? | Peak QPS and burst duration |
| **CPU** | How many vCPUs/cores does the host have, and is it shared with other workloads? | CPU quota, container limits, CPU throttling |
| **RAM** | How much memory is truly available for KDF after reserving for the app? | Memory limit, working set, overhead, instance count |
| **Network and infra** | Do DB, cache, IAM/MFA, and network latency contribute heavily to login? | Per-stage request traces |
| **Availability** | If one node fails, can remaining nodes handle the traffic? | N−1 redundancy factor, autoscaling, and health checks |
| **Security** | How much malicious traffic can reach the verify layer? | Rate limiting, anti-abuse, concurrency limits, and queues |
| **Algorithm changes** | How many legacy hashes need upgrading right after valid logins? | Rehash rate, impact of verify + hash on the same request |

**Do not use average time** as the sole criterion. An algorithm achieving 150 ms on a developer machine that causes multi-second p99 under CPU throttling is a poor operational setup, no matter how strong the KDF numbers sound.

### Non-KDF Needs

A login request also includes account lookup, state reading, policy checks, MFA/step-up, security logging, and session issuance. The KDF latency budget must be allocated out of the **full flow's SLO** and measured under representative loads, never taking the entire allowed login window as the KDF budget.

If the same instance serves other APIs, KDF CPU and RAM also compete with those APIs. Design resource isolation or task quotas so failed login requests do not degrade the entire product.

## 5. Budgeting CPU, RAM, and Concurrent Verifications

### 5.1. Memory: Multiply Cost per Verification by Concurrent Tasks

For a password hashing mechanism using roughly `M` MiB per computation, and `C` computations actually running concurrently:

```text
Approx_KDF_RAM = C × M + overhead
```

If each Argon2id call uses **64 MiB**, 32 concurrent verifications require roughly:

```text
32 × 64 MiB = 2,048 MiB = 2 GiB
```

This is only the algorithmic memory portion, **excluding** the runtime, DB client, HTTP workers, heap, thread stacks, library overhead, and other activities. A container with a 2 GiB RAM limit **should not** allow 32 such tasks to run concurrently.

In principle, if the dedicated RAM budget for KDF is `B` MiB, a theoretical upper bound can be estimated as:

```text
C_mem ≤ floor(B / M)
```

This bound is only for initial design: reduce it further for headroom and verify by tracking peak memory during load testing. For scrypt and libraries with specific overhead, use measured real memory instead of theoretical `M`.

### 5.2. CPU: Raising Cost Can Reduce Throughput

If effective CPU time per verification is `S` **core-seconds** (assumed measured) and `V` CPU cores are genuinely allocated to KDF, a simplified upper bound is:

```text
Theoretical_QPS ≲ V / S
```

Purely hypothetical example: each verification needs `0.20 core-seconds` and only `2 cores` are dedicated to KDF; the rough upper bound is **10 ops/second** before accounting for scheduling, resource sharing, contention, or headroom. This is **not a real measurement** for Argon2id, nor is it a throughput target to run continuously at 100% CPU.

CPU accounting can be more complex with multiple lanes, memory bandwidth, SMT, or shared resources. Do not infer throughput directly from the **wall-clock latency** of one request if the computation uses multiple cores.

### 5.3. Estimating In-Flight Tasks Using Little's Law

Under steady load, average in-flight tasks `L`, arrival rate `λ` (requests/second), and average task duration `W` (seconds) are related by:

```text
L = λ × W
```

**Hypothetical** example: an average of 40 requests require verification per second, with an average verification time of **0.25 seconds** under those measured conditions. If steady, average in-flight tasks are around **10**. At 64 MiB per task, the memory-hard portion alone averages roughly **640 MiB**.

If traffic increases 5x while verification time stays unchanged, the model yields **50 tasks**, needing around **3,200 MiB** before overhead. In reality, under CPU/RAM contention, verification time can **increase**, causing queued/active tasks to exceed this model. Therefore, enforce concurrency limits and queue controls rather than relying solely on the formula.

**Note:** Little's law uses **steady-state averages**; do not substitute p95 for `W` and interpret it as p95 concurrency, nor use it to predict short traffic bursts accurately.

### 5.4. Where Should Concurrency Limits Be Placed?

Apply limits per **instance or KDF execution pool** aligned with real resources. Limits can use semaphores/worker pools; a small bounded queue with backpressure, timeouts, and explicit overload rejection helps prevent unbounded request accumulation.

The practical limit must stay within **both RAM and CPU** budgets and leave room for rehashing, dummy hash computations, and other work. If KDF runs across multiple instances, calculate the aggregate: multiplying instances boosts capacity but also increases pressure on the credential store, anti-abuse system, and database.

## 6. A Reproducible Benchmarking Methodology

Benchmarks must run in a controlled test environment with **hardware specs matching or close to production**: CPU, quota, RAM, kernel, runtime, compiler, library version, container configuration, and resource-orchestration limits.

### Step 1. Select a List of Candidate Configurations

Do not test infinite combinations. Pick a few meaningful configs: current configuration; minimum baseline to evaluate from up-to-date guidance; and a few options increasing memory/passes/cost per risk goals. **Do not drop parameters below organizational security requirements just to get nice benchmark numbers.**

### Step 2. Measure a Standalone Hash/Verify

- Warm up the runtime; document library and configuration.
- Measure both **hash** time during registration/rehash and **verify** time during login, since both will appear together during upgrades.
- Collect many samples; record p50/p95/p99 when sample count is large enough for percentiles to be meaningful; measure across multiple runs.
- Monitor CPU, peak memory, and throttling metrics outside the test harness.
- Use **synthetic** passwords; never record real user passwords or hashes in reports.

### Step 3. Test Concurrent Load and Real Login Paths

Test with increasing concurrent requests, covering correct passwords, wrong passwords, nonexistent accounts, logins requiring hash upgrades, and valid MFA steps. These paths can have different costs. Never generate attack traffic against production outside authorized procedures.

Observe the difference between **KDF time** and **full request time**. Queuing can grow when CPU/RAM hit ceilings even if an isolated hash duration looks fine.

### Step 4. Measure Under Degraded Scenarios

- One node disconnects, leaving remaining nodes under heavier load.
- CPU throttled by quota or noisy-neighbor workloads on the same host.
- High rates of failed authentications or simulated credential stuffing in a test environment.
- Legacy hashes requiring mass upgrades after a rollout.
- Anti-abuse service or an upstream component experiencing high latency.

### Step 5. Evaluate Against Acceptance Thresholds

| Metric | Evaluation requirement |
|---|---|
| KDF p50/p95/p99 | Stable at target load, without abnormal tail latency |
| End-to-end login p95/p99 | Meets service SLO including DB, MFA, and session |
| CPU utilization/throttling | Retains headroom for failures and traffic spikes |
| RSS/peak memory, OOM | Does not exceed limits under high concurrent verifications |
| QPS and error rate | Meets real demand; does not enter unbounded queuing |
| Hash time during rehash | Does not create abnormal load spikes when many legacy hashes upgrade |
| Anti-abuse impact | Capable of capping bot-driven KDF load without locking out legitimate users en masse |

Do not accept a configuration merely because standalone benchmark times are low in an unloaded environment. Nor is there any basis to claim a particular millisecond count guarantees absolute defense: attacker hardware speeds do not necessarily match server hardware.

## 7. Python Example: Measuring Argon2id on a Test Machine

This example uses `argon2-cffi` to measure the **cost of clearly named configurations** on the host machine. It **does not recommend production settings**, does not benchmark concurrency or peak memory, and prints no hashes or passwords in its output.

```python
from __future__ import annotations

import math
import statistics
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type

# Synthetic test password; never use real user passwords.
TEST_PASSWORD = "chi-la-mat-khau-kiem-thu-argon2id"
SAMPLES = 20

# Parameter sets solely for controlled comparison on the test host.
# memory_cost is in KiB; 65536 KiB = 64 MiB.
CANDIDATES = {
    "candidate_A": dict(time_cost=2, memory_cost=32768, parallelism=1),
    "candidate_B": dict(time_cost=3, memory_cost=65536, parallelism=1),
}

def percentile_ms(samples: list[float], percentile: float) -> float:
    ordered = sorted(samples)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
    return ordered[index] * 1000

for name, cost in CANDIDATES.items():
    hasher = PasswordHasher(
        **cost,
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )

    # Warm-up to reduce first-initialization effects.
    warmup_hash = hasher.hash(TEST_PASSWORD)
    assert hasher.verify(warmup_hash, TEST_PASSWORD)

    hash_times: list[float] = []
    verify_times: list[float] = []

    for _ in range(SAMPLES):
        started = perf_counter()
        stored = hasher.hash(TEST_PASSWORD)
        hash_times.append(perf_counter() - started)

        started = perf_counter()
        assert hasher.verify(stored, TEST_PASSWORD)
        verify_times.append(perf_counter() - started)

    print(
        name,
        "hash_p50_ms=", round(statistics.median(hash_times) * 1000, 1),
        "hash_p95_ms=", round(percentile_ms(hash_times, 0.95), 1),
        "verify_p50_ms=", round(statistics.median(verify_times) * 1000, 1),
        "verify_p95_ms=", round(percentile_ms(verify_times, 0.95), 1),
    )
```

**Proper usage:** run in a test environment with explicit resource limits, repeat across multiple runs to assess variance, and record CPU/RAM/container config and library version on the test host. Then run **concurrent** load tests with a separate tool and measure RSS/CPU along with full-API latency. Never use single-threaded numbers to directly infer resistance against an adversary's GPU/ASIC hardware.

**Limitations of the example code:** 20 samples are only an initial illustration; p95 on a small sample size has limited confidence. The code does not measure concurrency, cgroup memory, background traffic, or estimate the success rate of a password-guessing campaign. Those aspects must be covered by proper infrastructure testing.

## 8. Making Decisions from Measurement Results

Evaluate against **constraints** rather than announcing a single maximum parameter:

1. **Security requirements:** is the algorithm suited for password hashing and do parameters satisfy current policy/recommendations?
2. **User experience:** does login p95/p99 at target load meet the SLO?
3. **Capacity:** do CPU, RAM, and memory bandwidth retain enough headroom if an instance fails or traffic rises?
4. **Bot defense:** does the system prevent untrusted actors from sending endless expensive verifications?
5. **Migratability:** can legacy records be verified and rehashed in a controlled manner?
6. **Operability:** are configuration, library version, metrics, and rollback mechanisms clearly managed?

### Adjusting by Resource Priority

| Benchmark finding | Options to consider | Follow-up measurements |
|---|---|---|
| CPU sufficient but RAM near limit | Evaluate lowering concurrent verifications, balancing memory cost and instance count | Peak memory, queue latency, memory-hard effectiveness |
| RAM available but CPU saturated | Tune concurrency, time cost, CPU quota, or CPU capacity | CPU core-seconds, throughput, throttling |
| Single login fast but p99 poor under load | Curb queue buildup, add backpressure, load-test across concurrency levels | End-to-end p95/p99, timeouts, errors |
| One node failure overloads the cluster | Increase headroom/load distribution or align verify limits with capacity | N−1 fault tolerance and scale-out speed |
| Many legacy hashes need upgrading | Reduce concurrent rehash spikes via controlled rollout | Upgrade rate, additional CPU/RAM, CAS updates |
| Cost looks adequate on server but users pick weak passwords | Check common/breached passwords, support passkeys/MFA | Risk from guessable passwords and ATO |

**Never trade away security by arbitrarily dropping cost during bot attacks.** Prioritize fixing login attempt limits, concurrency caps, queuing/backpressure, and scalability. If considering parameter changes due to long-term performance pressure, re-evaluate the threat model and security policy.

## 9. Scenario: Choosing Configuration for an Authentication Server

Assume a login API instance has:

- **4 GiB** RAM allocated for the entire process/container.
- **2 vCPUs** sharing resources with application tasks.
- The operations team provisionally reserves at most **1 GiB** for concurrent KDF computations.
- One Argon2id candidate uses **64 MiB** memory cost per verification (purely a test configuration).
- Login volume and invalid-attempt rate fluctuate over time.

Memory-wise, the simple bound is:

```text
1 GiB / 64 MiB = 16 concurrent verifications (theoretical bound)
```

**Do not immediately set the limit to 16**: there is library and runtime overhead plus RAM usage variance; 2 vCPUs may also bottleneck before reaching the RAM limit. The team can test lower concurrency limits sequentially—such as **8 then 12**—as **load-test points**, not pre-approved production thresholds. Choose a value only after observing latency, CPU throttling, RSS/peak memory, timeout rate, and throughput.

If capacity cannot serve expected load, combine anti-abuse triage, bounded queues, scaling out, or measured resource increases. Running more pods/instances only helps if aggregate resources and downstream components can bear the load.

### Required Verification Test

Execute in an authorized environment with synthetic data:

1. Measure standalone verify for the current Argon2id configuration and the new candidate.
2. Gradually ramp up valid login traffic, recording p95/p99 and RAM.
3. Introduce a representative rate of wrong passwords; observe verifications/second.
4. Simulate losing one instance and an abnormally high traffic spike.
5. Confirm that at resource limits, the system **remains available within its designed envelope**, without OOMs or unbounded hangs.
6. Evaluate rehashing for users with legacy hashes and account protection policies.

**The required output** is a decision record documenting hardware, algorithm, cost, library version, SLO, concurrency cap, load observations, residual risks, and the next review date. Writing down only "Argon2id m=…, t=…" without measurement records will be hard to maintain when hardware changes.

## 10. Raising the Work Factor Without Breaking Logins

When hardware gets stronger, organizations may raise the work factor or migrate from a legacy algorithm to a more suitable one. Yet the system already holds records created with **older algorithms and costs**.

Self-describing password hash strings (such as PHC for Argon2id) typically contain enough metadata to **verify using the original parameters**. Once verification succeeds, the application can evaluate whether the hash needs an upgrade and compute a new hash from the **password the user just entered**, with a **fresh salt**.

```mermaid
sequenceDiagram
    participant U as User
    participant Auth as Auth service
    participant DB as Credential store
    participant KDF as Password hashing library

    U->>Auth: Log in with password
    Auth->>Auth: Anti-abuse and verify-budget checks
    Auth->>DB: Fetch hash with old algorithm/cost
    DB-->>Auth: Stored hash
    Auth->>KDF: verify(password, storedHash)
    KDF-->>Auth: Match
    Auth->>Auth: Check MFA/risk/account status
    opt Hash needs upgrade
        Auth->>KDF: hash(password) with new cost, new salt
        KDF-->>Auth: Upgraded hash
        Auth->>DB: Conditional update if old hash unchanged
    end
    Auth-->>U: Issue session after full authentication
```

### Guardrails During Rehashing

- **Rehash only after successful verification.** If upgrading inline during login, account for **old verify + new hash** in CPU/RAM budgets and concurrency limits.
- **Conditional update** to avoid overwriting a password change that just happened in another request—for example, comparing the old `password_hash` or credential version on write.
- **Verify account status/MFA** per policy before granting full access. The upgrade path must never become a way to bypass security checks.
- **Never turn an old hash into a new hash by hashing the old digest** and treating it as an equivalent upgrade. Generating a true new hash requires the just-entered password or a password reset flow.
- **Long-inactive accounts:** consider requiring a secure password reset, especially when legacy algorithms are too weak.
- **Track rehash rates** and age cohorts of hashes; the system needs to know when support for legacy algorithms can be retired.
- **Never log** passwords, intact hashes, OTPs, or sessions; telemetry should contain permitted operational metadata only.

**For an already-compromised password**, raising the work factor on that same password does not erase the risk of the attacker knowing the secret. Evaluate forcing a password change, revoking suspect sessions, enabling MFA/passkeys, and executing incident response.

## 11. Protecting the Login Layer When the KDF Is Expensive

A higher work factor means every invalid request can consume extra CPU/RAM. Treat the verification path as a **finite resource** that must be defended.

### Recommended Control Flow

```text
login(request):
    account_key = normalize_identifier(request.identifier)

    # Check risk / limits by account, source, and globally.
    if anti_abuse.reject_or_challenge(account_key, request.context):
        return safe_failure_or_challenge()

    # Bound concurrent KDF executions.
    if not kdf_budget.try_acquire():
        return controlled_backpressure()

    try:
        stored_hash = credential_store.lookup(account_key)
        candidate_hash = stored_hash if exists else dummy_hash
        password_ok = password_hasher.verify(request.password, candidate_hash)
    finally:
        kdf_budget.release()

    anti_abuse.record_attempt(account_key, request.context, password_ok)
    if not exists or not password_ok:
        return generic_login_failure()

    # Evaluate additional steps; issue session only when complete.
    complete_risk_checks_and_mfa()
    return issue_authenticated_session()
```

This is **architectural pseudocode**; it does not fully handle timeouts, exceptions, race conditions, rehash updates, hiding account presence in responses, cookies/sessions, or distributed state across instances. In practice, ensure account existence is not leaked via HTTP codes, responses, or timing; manage dummy hash costs and anti-abuse branches consistently with your risk model.

Control layers to combine:

- **Multi-dimensional rate limiting:** by normalized account identifier, source, device/risk signals, and aggregate traffic.
- **Concurrent KDF limits:** grounded in real CPU/RAM, without unbounded queuing.
- **Controlled backpressure/challenges:** curb suspicious traffic while minimizing lockouts for legitimate users.
- **MFA or passkeys:** limit damage if a password is guessed or leaked; also protect recovery and factor-change flows.
- **Load monitoring:** CPU throttling, RAM, queue depth, KDF p95/p99, timeout rate, and impact on real users.

Do not rely solely on CAPTCHAs or single-IP thresholds: distributed traffic, legitimate NATs, and mobile devices can render those signals inaccurate.

## 12. Phased Rollout of a Cost Policy

Raising the work factor affects both data and operations, so manage it through a clear process:

1. **Profile the baseline:** algorithm, version, parameters, legacy hash ratio, SLOs, and performance on existing hardware.
2. **Select candidate configuration:** cross-check security policy and current guidance alongside capacity goals.
3. **Benchmark and load-test:** measure the metrics in this chapter on production-equivalent infrastructure.
4. **Enforce cluster/instance limits:** tune the KDF worker pool, bounded queues, anti-abuse, and monitoring.
5. **Canary / gradual rollout:** apply the new hash to a controlled slice of password creation/change flows, monitoring latency and errors. Ensure all instances can verify existing allowed formats.
6. **Enable conditional rehashing:** upgrade from validly verified passwords; cap impact when many users need rehashing simultaneously.
7. **Monitor and respond:** if errors spike, prefer rolling back the faulty code or adjusting load distribution. Do not lose the ability to verify newly created hashes.
8. **Review periodically:** revisit cost after changes in hardware, libraries, user scale, attack models, or compliance requirements.

### Rollback Risks

If a canary has already created hashes with the new parameters, the older application version must still be able to **verify the new hashes**. Rolling back libraries/configurations to a version lacking support for the new format can lock users out. Therefore, verifying **both old and new hashes** must be confirmed before expanding rollout.

A cost change can be rolled back in the **policy for creating new hashes**, but do not assume upgraded records will revert to old settings. A rollback plan should separate the configuration for future hashes from the ability to process existing data.

## 13. Common Mistakes When Choosing Cost

| Mistake | Why is it wrong? | How to handle it |
|---|---|---|
| Choosing parameters on a developer machine | CPU/RAM/quotas differ from production; numbers lack operational value | Benchmark on representative infrastructure |
| Using one cost number to compare all KDFs | Algorithms and parameter units differ | Compare across cryptographic risk, CPU/RAM, and workload |
| Maximizing cost for "absolute safety" | Can degrade logins and cause OOM/DoS; cannot save leaked passwords | Pick cost per policy, load, and resource budget |
| Measuring only 1 hash duration | Misses tail latency, RAM/CPU contention, and queue overload | Measure many samples and test concurrent load |
| Calculating Argon2id RAM as `memory_cost × parallelism` | `memory_cost` is usually **total memory for one Argon2id call**, not per lane | Multiply per-call memory by concurrent calls, plus overhead |
| Ignoring rehash during login | Legacy hashes need verify and rehash, adding rollout load | Budget separately and roll out in a controlled way |
| Rate limiting requests by IP only | Can be bypassed; NAT can trigger false positives | Combine account/source/global quotas and other signals |
| Lowering cost during credential stuffing | Weakens hash defense in offline leaks without fixing the root cause | Block bots, limit concurrent verifications, apply backpressure |
| Upgrading config while ignoring old hashes | Stored hashes keep old parameters and previously leaked data stays weak | Rehash after valid login, reset when needed, manage versions |
| Treating server speed as attacker speed | Adversaries can use different hardware or optimizations | Never infer absolute cracking time from a single benchmark |

## 14. Acceptance Checklist and Self-Check Questions

**Checklist:**

- [ ] Use dedicated password hashing (prefer Argon2id where appropriate; scrypt/bcrypt/PBKDF2 per constraints); never use plain SHA-256/MD5 for passwords.
- [ ] Every record has a unique random salt and stores algorithm, cost, salt, and digest for verification/upgrades.
- [ ] Hardware profile, CPU quota, memory limit, library version, and login SLO are documented.
- [ ] Benchmarked both standalone hash/verify and concurrent load; tracked p95/p99, CPU, RAM, throughput, and queues.
- [ ] Budgeted concurrent KDF count, leaving room for the application and node-failure scenarios.
- [ ] Anti-abuse precedes KDF, with concurrency limits and finite queues/backpressure.
- [ ] Wrong-password, nonexistent-account, rehash, and MFA scenarios tested in a suitable environment.
- [ ] Controlled legacy hash upgrade path that preserves compatibility during canary/rollback.
- [ ] Cost reviewed after hardware changes, library updates, and new security guidance.
- [ ] No passwords, OTPs, tokens, or intact hash records written to standard logs/telemetry.

**Self-Check Questions:**

1. Why is Argon2id `time_cost=3` not equivalent to bcrypt `cost=12`?
2. With Argon2id using `64 MiB`/call and 24 truly concurrent verifications, roughly how much algorithmic memory alone is needed?
3. Why can concurrency not be selected based on RAM alone while ignoring CPU/throttling?
4. What is the difference between p95 of a single hash and p95 of the entire login flow?
5. Why does raising the work factor reduce offline guesses while potentially causing DoS if anti-abuse is missing?
6. If a legacy hash uses a low cost, when can it be upgraded without forcing the user to reset their password?
7. Why must a code rollback after canary keep the ability to verify hashes created by the canary version?
8. Why does a server benchmark not reveal the exact password-guessing speed of an attacker's GPU/ASIC?

**Conclusion:** choosing a work factor is a decision grounded in **threat modeling and real resource measurements**. The KDF must be expensive enough to raise the cost of offline password guessing while remaining operable under both legitimate and anomalous traffic. Picking a suitable algorithm, using independent salts, measuring CPU/RAM/latency under real load, capping concurrent verifications, and upgrading hashes in a controlled way are inseparable parts of a secure password storage and verification system.
