# Server memory limits during password verification

## 1. Why does memory hardness change server design?

Within the **Memory hardness** chapter, the **"Server memory limits"** lesson focuses on an operational question: **If password verification is intentionally designed to consume substantial memory, how must the server cap the number of concurrent verifications?**

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the overall objective is storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, and practicing salting, cost tuning, hash upgrades, and login-flow protection.

A **memory-hard password KDF** forces whoever tests guesses to use substantial memory, making concurrent evaluation of massive guesses on specialized hardware costlier. This is a security benefit if the hash database is stolen. Yet the authentication server itself must execute the KDF every time a user enters a password. Consequently, memory limiting is essential to avoid service overload or denial-of-service abuse.

After this lesson, you will be able to:

- Distinguish memory hardness from merely increasing CPU time.
- Calculate memory budgets for **genuinely active** hash/verify calls, including headroom and overhead.
- Design concurrency caps, bounded queues, and load shedding **before** the KDF.
- Read Argon2id and scrypt parameters accurately and compare them with bcrypt/PBKDF2.
- Measure RSS, memory limits, OOMs, and latency under load on real servers/containers.
- Plan hash upgrades while preserving legitimate login availability.

## 2. What does memory hardness protect, and what does it not protect?

### 2.1. Offline guessing from a hash database

When a copy of the password hash store leaks, attackers can test candidate passwords **offline**. They extract the salt and parameters from each record, recompute the KDF, and compare digests. Rate limiting on the login endpoint cannot restrict computations on their side.

- With a **fast hash** like raw SHA-256, each attempt is relatively cheap; adding per-record salts prevents precomputation and cross-record reuse, yet does not turn SHA-256 into a slow password KDF.
- With **bcrypt or PBKDF2** at appropriate costs, each attempt demands additional computational work; memory consumption is not the prominent defensive trait as in Argon2id/scrypt.
- With **Argon2id or scrypt**, each attempt must also use configured memory. Memory bandwidth and capacity constraints alter the cost of testing many candidates in parallel.

Memory hardness **does not** increase the entropy of user-chosen passwords and does not turn a leaked password into a safe secret. Common passwords remain at risk of early guessing; known passwords can be used in credential stuffing. Weak/breached password checks, MFA or passkeys, and login-flow abuse controls remain necessary.

### 2.2. Attacks through the login interface

When attackers submit large volumes of **online** verification requests, each request can make the server consume CPU and RAM. Without controlling traffic and active KDF counts, the password-protection mechanism itself can become an overload vector.

```mermaid
flowchart LR
    A["External login request"]
    B["Rate limit / early risk check"]
    C["KDF quota and queue"]
    D["Verify password via memory-hard KDF"]
    E["Check MFA / session policy"]
    F["Success / failure response"]
    G["Backpressure / challenge / graceful rejection"]

    A --> B
    B -- "Accepted" --> C
    B -- "High risk" --> G
    C -- "Slot and resources free" --> D --> E --> F
    C -- "Budget exhausted" --> G
```

The more memory-intensive the KDF, the less sufficient **IP-only rate limiting** becomes: distributed bots can still trigger more verifications than the server can afford. Designs must block or throttle across multiple dimensions, then cap **the KDF work itself**.

## 3. Reading algorithmic memory parameters accurately

| Algorithm | Key parameters | Memory traits to understand | Notes |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | `memory_cost` is typically **total memory for one KDF call**, in KiB across many libraries | `parallelism` is internal concurrency; never multiply memory cost by lane count |
| **scrypt** | `N`, `r`, `p`, sometimes `maxmem` | Core memory is roughly `128 × N × r` bytes; real usage includes overhead | `p` and parallel implementations can alter actual consumption |
| **bcrypt** | `cost` | Work factor primarily raises CPU work; not a memory-hard KDF like Argon2id/scrypt | Many implementations enforce a 72-**byte** password limit |
| **PBKDF2** | Iteration count, PRF/HMAC | Primarily raises CPU work, relatively low memory | May satisfy compatibility/audit requirements, but lacks the same memory hardness |

New systems typically consider **Argon2id** when infrastructure and libraries support it; **scrypt** is an alternative memory-hard option. The final choice also depends on organizational, compatibility, and compliance requirements.

### 3.1. Argon2id: what is memory cost?

In a library whose `memory_cost` unit is **KiB**:

```text
memory_cost = 65536 KiB = 64 MiB
time_cost   = 3
parallelism = 2
```

This is a **syntax illustration**, not a universal security threshold. In this API style, one call uses roughly **64 MiB of algorithmic memory** (plus overhead), not `64 × 2 = 128 MiB` just because `parallelism=2`.

However, if **20 Argon2id calls genuinely run concurrently**, algorithmic memory is roughly:

```text
20 × 64 MiB = 1280 MiB = 1.25 GiB
```

Total process memory also includes runtime heap, HTTP server, DB connections, stacks, buffers, allocator metadata, and other tasks. Measured **RSS / working set / peak memory** determines operational limits.

### 3.2. scrypt: watch actual memory

For scrypt, the approximate formula for the core memory region is:

```text
M_scrypt ≈ 128 × N × r bytes
```

Hypothetical example `N = 2^15`, `r = 8`:

```text
128 × 32768 × 8 = 33,554,432 bytes = 32 MiB
```

This is an **estimate of the main component**, not an exact RSS ceiling. Libraries may allocate additional buffers; different `p` implementations or thread counts can also affect usage. Never rely solely on the formula to set container `memory limit`.

### 3.3. bcrypt and PBKDF2 ease RAM pressure, yet are not equivalent

bcrypt and PBKDF2 generally need less RAM per operation. That can help sustain more concurrent verifications on low-RAM infrastructure, yet **does not mean they achieve equal offline-guessing resistance** to an Argon2id/scrypt setup merely because server latency looks similar.

Adversaries can use specialized hardware with CPU/GPU/memory characteristics different from your server. A 200 ms verify time on one server does not permit concluding "each attacker guess also costs 200 ms."

## 4. Difference between container memory limits and physical RAM

When deploying on VMs, containers, or Kubernetes, **the KDF budget must be calculated from the resource limit actually enforced on the process**, not total host physical RAM.

Common concepts:

| Metric / setting | Meaning for KDF |
|---|---|
| **Host physical RAM** | Entire machine's memory, potentially shared across many workloads |
| **Container/cgroup memory limit** | Memory cap a process/container can use; exceeding it risks OOM kill or allocation failure |
| **RSS / working set** | Memory actively used by the process per the OS; observe both trends and peaks |
| **Memory peak** | Peak consumption, crucial when multiple KDFs run concurrently |
| **Runtime heap limit** | Often excludes native allocations, especially regions allocated for Argon2id/scrypt |
| **Kubernetes memory request** | Used for scheduling and some resource policies; not automatically a dedicated private RAM buffer |
| **Kubernetes memory limit** | Enforces usage ceiling; exceeding it risks OOMKilled |
| **Swap** | Can cause severe latency spikes; never treat swap as a stable performance budget for KDFs |

For example, a pod runs on a 32 GiB RAM host, yet the container has a **2 GiB** limit. Budgeting must start from **2 GiB**, subtracting baseline memory, reserve, and other shared usage. You cannot allow 100 concurrent 64 MiB Argon2id calls by arguing the host has plenty of RAM.

**Especially in garbage-collected runtimes:** native memory allocated by KDFs may not show up fully in application-exported heap metrics. Collect both cgroup/OS metrics and runtime metrics during evaluation.

## 5. Calculating memory budgets and concurrent verifications

### 5.1. Initial planning formula

Let:

- `L`: memory limit applied to the instance/container (MiB).
- `B`: measured baseline memory of the app and local dependencies (MiB).
- `R`: reserve for load spikes, heap fluctuations, other tasks, and measurement uncertainty (MiB).
- `M`: **peak incremental memory** when running one KDF call, measured under realistic conditions (MiB).
- `C`: number of KDF calls allowed concurrently.

A theoretical RAM-based upper bound is:

```text
C_memory ≤ floor((L − B − R) / M)
```

Use this formula only when `L > B + R`; otherwise the available KDF budget is **0** and the design or resources must change. This is a **planning formula**, not a guarantee against OOM: RAM costs do not always add strictly linearly.

### 5.2. Numerical example

An authentication container has:

| Component | Assumed figure |
|---|---:|
| Memory limit `L` | 2,048 MiB (2 GiB) |
| Measured baseline memory `B` | 620 MiB |
| Reserve memory `R` | 400 MiB |
| Peak incremental memory for one Argon2id call `M` | 70 MiB |
| Remaining for KDF | 2,048 − 620 − 400 = 1,028 MiB |

Thus:

```text
C_memory ≤ floor(1028 / 70) = 14 calls
```

**14 is a RAM-derived upper bound, not a setting to deploy immediately.** CPU, RAM bandwidth, latency, and queues may put the effective limit lower. The team can test thresholds like **6, 8, 10, 12** in a test environment and choose based on p95/p99, peak RSS, CPU throttling, and error rates.

If peak-hour baseline memory grows from 620 to 850 MiB, the RAM bound changes too. Hence measure under **heavy baseline conditions**, not just idle servers.

### 5.3. Governing CPU and memory together

Even if RAM suffices for 14 calls, an instance with only 2 vCPUs may saturate at fewer calls. A reasonable concurrency cap must satisfy all of:

```text
C_allowed ≤ min(C_memory, C_cpu, C_policy)
```

where `C_cpu` is determined by CPU load testing, memory performance, and latency targets; `C_policy` is a cap set to protect the service, prevent abuse, or retain headroom.

`C_cpu` cannot be inferred accurately from a single idle timing run. With `parallelism > 1`, one Argon2id call can use multiple internal compute resources, causing concurrent calls to contend for CPU/RAM bandwidth.

### 5.4. Account for rehash costs in the budget

During one login, the system may **verify an old hash**, then **create a new hash** under current parameters. If both execute sequentially and release memory cleanly, peak memory need not equal their sum. Yet **CPU/time cost** still increases, and if other requests run concurrently, total active memory can climb noticeably.

Hash creation during registration, password change, password reset, or rehashing must all share the **KDF budget**. Do not place a semaphore solely on `/login` while leaving other hash-generating flows unprotected.

## 6. Admission control architecture for KDFs

**Admission control** decides whether an incoming request may consume KDF resources at that moment. It is the direct safeguard when memory-hard KDFs create heavy RAM demand.

A sound processing sequence:

1. Receive the request and apply input size limits, timeouts, TLS, and required syntax validation.
2. Normalize the account identifier per system rules; run anti-abuse checks by account, source, time window, and global traffic.
3. Inspect service availability and **active KDF slot count**.
4. If quota remains, acquire a KDF slot and verify within a managed worker pool.
5. If quota is exhausted, enqueue into a **bounded queue** or return a graceful load-shedding response matching product design.
6. Release resources only when KDF work **has genuinely finished**, even if the client disconnected.
7. Emit safe operational metrics, complete MFA/risk checks, and issue a session only when all authentication policies pass.

### 6.1. Using semaphores properly

A **semaphore with `K` permits** allows at most `K` concurrent KDF tasks within one process. If the system runs multiple processes inside the same container and each has its own semaphore, total concurrency can reach **process_count × K**. Therefore, budget within **the exact scope sharing the memory limit**.

Hypothetical example: a container runs 4 worker processes, each allowing 8 concurrent Argon2id calls, so the container-wide bound can reach **32 calls**, not 8. At 64 MiB each, algorithmic memory alone can reach 2 GiB before overhead; this easily breaches a 2 GiB limit.

If each pod runs one process with its own limit, manage locally per pod. If multiple pods share another resource (DB or a KDF service), also monitor cross-pod budgets and shared services.

### 6.2. Worker pools, queues, and backpressure

An unbounded queue merely **shifts overload risk** from the KDF onto pending requests, request-buffering memory, timeouts, and user experience. Configure:

- **Caps on genuinely active KDF tasks** based on RAM/CPU budgets.
- **Caps on queued requests**, maximum request age, and suitable timeouts.
- **Execution time limits** and graceful error handling; a running native KDF might not abort immediately even if the request is canceled.
- **Appropriate fairness/priority** so one account group or traffic source cannot monopolize all slots.
- **Load shedding** allowing sensible retries without triggering aggressive retry storms.

Never let client or proxy retries multiply verification attempts exponentially while the service is busy. Align retry behavior and error responses across tiers.

### 6.3. Do not release permits too early

In asynchronous systems, a common bug occurs when request cancellation or timeout causes code to **release the slot**, while the native KDF continues running on a background thread. A new task acquires the slot, pushing **actual** running KDFs past the limit.

Permits must be bound to the **execution lifecycle of the computation**, released only once the worker finishes or termination is confirmed. Cancellation, timeouts, and semaphores must be tested under load, especially when libraries use native thread pools.

### 6.4. What to do when RAM is insufficient?

Never automatically **lower the work factor**, swap to SHA-256, or skip hashing just to keep login "fast" when RAM fills up. Appropriate actions include:

- Lower concurrent KDF caps and trigger backpressure.
- Filter or challenge suspicious requests before calling verify.
- Adjust infrastructure capacity, worker-pool partitioning, and memory headroom.
- Re-evaluate KDF parameters through security review and benchmarking if resource limits are a persistent constraint.

If a verify call fails due to out-of-memory, never treat it as a **successful verification** or return a status leaking account existence. Record the technical error via controlled telemetry and respond safely.

## 7. Pseudocode for a KDF-bounded login flow

The following illustrates resource-control boundaries. This is **pseudocode**, not production-ready copy-paste code.

```text
authenticate(identifier, password, context):
    key = normalizeIdentifier(identifier)

    # Block/throttle risky traffic before spending KDF RAM.
    precheck = antiAbuse.evaluate(key, context)
    if precheck.denied:
        audit("login_precheck_denied", key, context)
        return genericFailureOrChallenge()

    # acquire() enforces concurrency; queue is bounded with timeout.
    permit = kdfPool.acquire(timeout=short_wait)
    if permit unavailable:
        metrics.increment("kdf_admission_rejected")
        return controlledServiceBusyResponse()

    try:
        record = credentialStore.lookup(key)
        # For non-existent accounts, consider a dummy hash of the same
        # configured algorithm/cost to reduce timing leakage.
        stored = record.passwordHash if record exists else dummyHash

        # Execute on a worker with an explicit lifecycle.
        matches = passwordHasher.verify(password, stored)
    finally:
        # Release only after the KDF has actually completed.
        permit.release()

    antiAbuse.recordAttempt(key, context, matches)

    if record does not exist or not matches:
        return genericLoginFailure()

    if not accountEligible(record):
        return genericLoginFailure()

    risk = evaluateRiskAndRequiredFactors(record, context)
    if not risk.completed:
        return additionalVerificationOrFailure()

    # Upgrade hash if needed within a separately governed KDF budget.
    maybeUpgradeHashWithSafeConcurrency(record, password)

    return issueSessionAfterFullAuthentication(record)
```

Details required in real implementations include handling library exceptions, malformed hashes, multi-process/pod coordination, client disconnects, timeouts, queue bounds, reset/MFA protection, rehash coordination, and preventing account enumeration. **Never** log passwords, raw salts with digests, OTPs, or session tokens.

A dummy hash matching the real hash cost can reduce authentication timing differences between existing and non-existing accounts, yet it also **consumes RAM/CPU**. Therefore, account for it in the KDF budget and pair it with early anti-abuse filtering.

## 8. Measuring real memory and verifying limits

### 8.1. Measure in the true runtime environment

The most reliable measurements come from an environment matching production in CPU, RAM bandwidth, kernel, cgroups, container runtime, process count, library version, and deployment configuration.

Measurement checkpoints:

| Checkpoint | Data to record |
|---|---|
| Idle (no verify) | Baseline RSS/working set, cgroup memory, baseline CPU |
| Single verify | Incremental KDF peak, hash and verify latency |
| Concurrent verifications | Peak memory, allocation rate, throughput, CPU, and contention |
| Queue starts filling | Queue depth, wait time, timeouts, shed rate |
| One pod/node lost | Remaining pods' ability to serve within memory limits |
| Post-login rehash | Old verify + new hash cost and p95/p99 impact |
| Simulated bad traffic | Does memory stay under limits and service remain available? |

Do not read only framework **heap metrics**: Argon2id/scrypt libraries can allocate memory outside managed heaps. Monitor **cgroup current/peak**, OOM events, RSS, or equivalent OS metrics. Also watch CPU throttling and latency, because memory-hard KDFs consume CPU and RAM bandwidth too.

### 8.2. Load-testing methodology

1. Define KDF parameters and resource limits on the test host.
2. Generate **synthetic** accounts and passwords—never use real credentials.
3. Measure single verify latency after warm-up, then ramp **genuinely concurrent** verify calls under control.
4. Measure peak memory and impact on login p95/p99, not just averages.
5. Add password change/rehash operations, non-existent accounts, and MFA flows to observe mixed costs.
6. Test client timeout/disconnect while a KDF is running; confirm permits are not released early.
7. Simulate reduced replicas and abusive traffic in an authorized environment, verifying safe load shedding.
8. Document configuration, results, budgets, and review triggers.

Do not intentionally push production systems to OOM. Stop controlled load tests at defined thresholds and verify the service sheds load as designed.

### 8.3. Metrics for operational dashboards

- `kdf_active`: number of KDF tasks currently executing within limits.
- `kdf_pending`: queued requests, distinct from active tasks.
- `kdf_wait_duration` and `kdf_verify_duration`: queue wait and KDF execution latency.
- `kdf_admission_rejected`: requests rejected due to exhausted slots/budget.
- `memory_current`, `memory_peak`, OOM events: per container/cgroup.
- CPU utilization, CPU throttling, login p95/p99, and timeout/error rates.
- Rehash rate, malformed/incompatible hash rate, and KDF load from password-change flows.

Metric labels should include algorithm, parameter group/policy, and operation type at a level that **never exposes identifiers, passwords, or hashes**. Do not label metrics by individual email or user ID, as that explodes cardinality and leaks data.

## 9. Python budgeting calculation example

The small snippet below performs only **preliminary capacity arithmetic**. It does not run a KDF or measure real memory. In production, `kdf_peak_mib` must come from benchmarks tracking allocations and cgroup limits.

```python
from math import floor

def memory_concurrency_ceiling(
    limit_mib: int,
    baseline_mib: int,
    reserve_mib: int,
    kdf_peak_mib: int,
) -> int:
    if kdf_peak_mib <= 0:
        raise ValueError("kdf_peak_mib must be greater than 0")
    if min(limit_mib, baseline_mib, reserve_mib) < 0:
        raise ValueError("Memory budgets cannot be negative")

    available = limit_mib - baseline_mib - reserve_mib
    if available <= 0:
        return 0

    return max(0, floor(available / kdf_peak_mib))

ceiling = memory_concurrency_ceiling(
    limit_mib=2048,   # 2 GiB container
    baseline_mib=620, # App and dependencies
    reserve_mib=400,  # Headroom
    kdf_peak_mib=70,  # Assumed measurement for one verify
)

assert ceiling == 14
print("Theoretical memory ceiling:", ceiling)
```

**Interpretation:** the result 14 indicates only an upper bound under a simple additive memory model. It **does not authorize** running 14 KDFs simultaneously: you must also measure CPU, memory bandwidth, execution time, and limits across processes sharing the container.

Nor does this code represent peak memory under mixed workloads, allocator fragmentation, or libraries retaining memory buffers after hashing. Evaluate using observed measurements.

## 10. Limits from hash metadata and untrusted input

Modern hash strings typically carry the algorithm and parameters used at creation. Illustrative example of an Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

The `m=65536` parameter in KiB corresponds to 64 MiB. This is **not a valid hash string** because `<...>` segments are placeholders.

During verification, libraries may parse **parameters embedded in the hash**, rather than recomputing with "current defaults." This is required for compatibility with older hashes, yet raises an operational question: **What if a record is corrupted or altered to specify enormous parameters?**

- Use library-supported formats and parsers; do not manually split strings to extract parameters.
- Strictly prevent external parties from controlling the hash string passed into verify.
- Enforce acceptance bounds on algorithm/version/cost per policy, while maintaining a path for valid legacy hashes.
- Ensure malformed hashes or hashes exceeding resource policy fail as **controlled errors**, rather than causing unbounded RAM allocation or crashing the service.
- When migrating data, validate metadata upfront and plan upgrades once valid passwords are supplied.

Never downgrade existing hash records to lower cost to "fix" parser errors or server load. Instead, identify the anomalous data source and enforce proper bounds.

## 11. Upgrading work factors and version compatibility

### 11.1. Verifying legacy hashes with legacy parameters

Secure hash storage preserves complete **algorithm, version, cost, salt, digest**, usually in a self-describing string. When cost policy changes, the application must still verify legacy hashes using their stored parameters.

If the entered password matches and policy requires an upgrade:

1. Verify the old hash using the appropriate library.
2. Check account status and additional authentication factors per policy.
3. Rehash **the newly entered password** with the current algorithm and cost, using a new salt.
4. Perform a conditional update to avoid overwriting a concurrent credential change.
5. Track rehash cost and schedule within the resource budget.

You cannot convert an old hash into an equivalent new hash merely by hashing the old digest again; the system requires the input password or a secure password reset flow. If a password has already been compromised, raising the work factor for that same password **does not** eliminate the risk that someone knows it.

### 11.2. Challenges when raising memory cost

Suppose new records move from 32 MiB to 64 MiB memory cost. If many users log in post-rollout, some requests will sequentially:

- Verify a legacy 32 MiB hash.
- Generate a new 64 MiB hash.
- Perform other login checks.

When KDFs run properly in sequence, a single request's peak may stay close to the larger operation plus overhead. Yet throughput and total cluster CPU/RAM needs shift, especially across many active threads. Benchmark **mixed workloads with rehashing**, rather than extrapolating solely from fresh verifications.

**Canaries and rollbacks:** if a release already created hashes with new parameters/formats, rolling back code must preserve the ability to verify those hashes. Reverting the hash-creation policy **does not revert already upgraded database records back to the old version**.

### 11.3. Review cadence

Re-evaluate whenever changing hardware, cgroup limits, worker counts, library versions, Argon2id/scrypt configurations, compliance rules, or traffic patterns. Every decision record should cite benchmark metrics, threat-model assumptions, and concrete resource caps—not just a single `memory_cost` figure.

## 12. Hands-on scenario: authentication pod OOMKilled

A system runs three authentication pods. Each pod has:

- Memory limit: **1,024 MiB**.
- Peak-hour baseline memory: **420 MiB**.
- Desired reserve: **200 MiB**.
- Each Argon2id call uses 64 MiB memory cost, assumed measured peak **72 MiB**.
- Each pod runs **4 processes**, and each process has its own semaphore capping at **4** concurrent verifications.

**Initial calculation:**

```text
KDF budget ≈ 1024 − 420 − 200 = 404 MiB
RAM-based bound ≈ floor(404 / 72) = 5 calls / pod
Current cap = 4 processes × 4 calls = 16 calls / pod
Incremental peak alone can reach ≈ 16 × 72 = 1152 MiB / pod
```

That 1,152 MiB figure **excludes the 420 MiB baseline memory**, so the current configuration can far exceed the memory limit. Pods getting OOMKilled under load is unsurprising under these assumptions.

**Remediation steps:**

1. Verify actual process count, OOM timestamps, cgroup memory peak, and active KDF counts; do not rely solely on heap metrics.
2. Enforce the cap **at the pod level or via a shared pool spanning the memory-limit boundary**, rather than letting each process issue 4 uncoordinated permits.
3. Start testing below the 5-call bound; select the operational threshold via CPU/RAM benchmarks and SLO requirements.
4. Add anti-abuse filtering, bounded queues, backpressure, and retry protection when admission control is full.
5. If throughput is insufficient, scale resources or scale out based on measured capacity, including testing a one-pod-loss scenario.
6. Preserve a strong password KDF while fixing throttling; adjust cost only through security review and benchmarking.
7. Test concurrent logins, wrong passwords, dummy hashes, password changes, and rehashing; confirm zero OOMs.

**Lesson learned:** a container's memory limit is not implicitly divided evenly across processes. Every KDF-executing worker sharing the same RAM boundary shares one real budget.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Multiplying Argon2id `memory_cost` by `parallelism` to get per-call memory | Misestimates algorithmic memory | Read `memory_cost` per API docs and measure real peak memory |
| Measuring only single-call verify latency | Misses peaks and contention when many requests arrive | Load-test across concurrency levels; measure cgroup/RSS and p95/p99 |
| Giving each process its own semaphore while treating it as pod-wide | Total KDFs exceed container budget | Coordinate quotas at the memory-limit scope |
| Unbounded request queues | OOM from pending requests or prolonged timeouts | Bounded queues, backpressure, admission control |
| Releasing permits on HTTP timeout while KDF keeps running | Actual KDFs exceed limits, risking OOM | Bind permits to the true KDF task lifecycle |
| Watching only Java/Node/Python managed heaps | Misses native memory allocated by cryptographic libraries | Monitor OS/cgroup current/peak memory and OOM events |
| Omitting dummy hashes and rehashes | Load peaks exceed estimates during failed logins or post-rollout | Budget across all KDF create/verify paths |
| Lowering cost under suspicious request spikes | Weakens offline guessing defense | Rate limits, step-up challenges, worker pools, queues, and capacity planning |
| Assuming plentiful RAM eliminates the need for KDF caps | CPU/RAM bandwidth can still saturate and memory can spike | Bound concurrency by RAM, CPU, and SLOs together |
| Switching to raw SHA-256 to save RAM | Removes proper defense against offline password guessing | Use a real password KDF and govern server resources |
| Believing a memory-hard KDF replaces MFA | Leaked passwords can still be used to log in | MFA/passkeys, credential-stuffing defenses, and session governance |

## 14. Acceptance checklist and self-check questions

**Checklist:**

- [ ] Credential store uses purpose-built password hashing with unique random salts; never stores decryptable passwords.
- [ ] Argon2id/scrypt parameters are tuned via benchmarks on production-equivalent infrastructure.
- [ ] Identified the **true memory limit**, baseline, headroom, and incremental peak memory per KDF call.
- [ ] Concurrent KDF tasks are capped within the shared resource boundary, across multiple processes and hash/rehash flows.
- [ ] Bounded queues, timeouts, and backpressure are tested; permits release only when the KDF task completes.
- [ ] Peak memory, OOM events, CPU throttling, KDF latency, login p95/p99, and shed rates are monitored.
- [ ] Early anti-abuse checks operate per account, source, and global traffic; never rely solely on a single IP counter.
- [ ] Non-existent account flows, malformed hashes, and dummy hashes are included in the budget.
- [ ] Hash upgrades preserve old/new format compatibility, generate new salts, use conditional updates, and include a code rollback plan.
- [ ] MFA/passkeys or additional risk checks align with risk, covering account recovery flows too.
- [ ] Passwords, OTPs, tokens, and full hashes are never emitted into logs/telemetry.

**Self-check questions:**

1. Why does a memory-hard KDF raise offline attacker costs while also creating DoS risk for the server?
2. With `memory_cost=64 MiB` and `parallelism=4` in a common Argon2id API, should you budget 256 MiB for a single call? Why or why not?
3. Container 2 GiB, baseline 620 MiB, reserve 400 MiB, peak per verify 70 MiB: what is the theoretical RAM bound? Why shouldn't it be deployed immediately as the setting?
4. If a pod runs four processes and each has an 8-permit semaphore, what is the pod-wide maximum concurrency?
5. Why can releasing a semaphore on request cancellation while the KDF thread is still running push the system over budget?
6. Why must you measure cgroup/RSS rather than only the programming language's heap?
7. When increasing Argon2id memory cost, how must old hashes be handled so users can still log in?
8. Why should you never downgrade password KDFs to SHA-256 during overload?
9. If using PBKDF2 instead of Argon2id to save RAM, what trade-off must be evaluated in the threat model?
10. Why can't an attacker's guessing capacity be predicted accurately from server verify latency alone?

**Takeaway:** memory hardness delivers real benefits only when a system chooses **an appropriate KDF, salt, and cost** while governing **the memory consumed by concurrent KDF executions**. Budget from true memory limits, measure peaks under load, bound worker pools and queues before hitting OOM, and maintain consistent hash-upgrade and login protections.
