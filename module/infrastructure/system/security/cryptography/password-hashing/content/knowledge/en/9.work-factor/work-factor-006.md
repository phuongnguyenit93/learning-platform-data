# Cost for Login: Choosing a Safe and Viable Work Factor

## 1. Why Does Login Need to Pay a Computational Cost?

When a user logs in with a password, the server must check whether the submitted password corresponds to the stored **password hash**. A secure system **never stores plaintext passwords**; instead, it uses a dedicated algorithm such as **Argon2id, scrypt, bcrypt, or PBKDF2**, together with a random salt and cost parameters.

**Work factor** is the umbrella term for the amount of resources a password hashing algorithm requires to process **one hash creation or verification**. Raising the work factor makes each password-guessing attempt pricier for an attacker who has stolen hash data; at the same time, **every legitimate or incorrect-password login consumes more server resources**.

Here is the core trade-off:

- **Work factor too low:** an attacker can test vast numbers of candidate passwords offline after obtaining a copy of the database.
- **Work factor too high:** login latency increases; CPU/RAM stay occupied longer, risking queue buildup and overload under high request volume.
- **Calibrated work factor:** per-attempt cost is high enough within the acceptable bounds of the authentication system and its resource budget.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, choosing a work factor must balance three goals simultaneously: defending against offline guessing, verifying passwords properly, and keeping the login flow stable. Salts, hash upgrades, MFA, and login controls work alongside the work factor, yet address distinct parts of the problem.

> **Principle:** Computational cost is both part of security policy **and** part of performance engineering. Never pick parameters just because an example online runs or because login feels fast on a developer machine.

## 2. What Does the Work Factor Change in a Single Login?

A single login involves more stages than comparing passwords:

1. Accept the connection over TLS, parse the request, and enforce payload size and input bounds.
2. Apply anti-abuse controls; look up the user and credential state.
3. Read the hash record containing algorithm, salt, parameters, and stored output.
4. Execute the **password hash verification function**, typically the intentionally most CPU- or memory-intensive stage.
5. If matched, continue checking account status, MFA, and risk policies; issue a session only if valid.
6. Optionally compute a **new hash** when parameter upgrades are needed during a successful login.

~~~mermaid
flowchart TD
    A["Receive login request over TLS"] --> B["Rate limit and validate input"]
    B --> C["Look up status + password hash"]
    C --> D["KDF.verify: use stored salt and cost"]
    D --> E{"Password matches?"}
    E -->|"No"| F["Record failure, generic response"]
    E -->|"Yes"| G["Check MFA and session-issuance conditions"]
    G --> H{"Hash needs upgrade?"}
    H -->|"Yes"| I["Compute new hash with new salt and new cost"]
    H -->|"No"| J["Issue secure session"]
    I --> J
~~~

Verification via a password KDF is **intentional cost**, not latency from poorly written code. Never optimize by dropping the KDF, switching to direct SHA-256, or caching **plaintext passwords**. By contrast, redundant queries, DB connection waits, and unnecessary session allocations should still be optimized normally.

Key point to remember: during verification, the library must use the **salt and parameters embedded in the stored hash**. Never generate a fresh salt or use current costs to compute another hash string and compare directly against the old string. When the library provides one, call its `verify()` API.

## 3. Algorithms Express Work Factors Differently

A **work factor** is not necessarily a single number. Depending on the algorithm, cost can come from operation count, memory footprint, and multi-thread utilization.

| Algorithm | Key parameters | Impact on verification | Operational considerations |
| --- | --- | --- | --- |
| **Argon2id** | `m` (memory, usually KiB), `t` (passes), `p` (parallelism) | Can consume substantial RAM and time; independently tunable cost axes | Compute total memory during concurrent logins; raising `p` alters thread usage and latency |
| **scrypt** | `N` (cost), `r` (block size), `p` (parallelization) | Requires CPU and memory; in typical implementations, core memory is ~`128 × N × r` bytes excluding overhead | Set memory bounds and validate input parameters; `N` is typically a power of 2 |
| **bcrypt** | `cost` / log-rounds | Work grows exponentially, roughly doubling when `cost` increases by one | Primarily tunes compute time; many libraries have an input limit around **72 bytes** |
| **PBKDF2** | Iteration count, PRF such as HMAC-SHA-256 | Raising iterations typically increases CPU cost nearly linearly | Lacks memory-hard properties like Argon2id/scrypt; keep configs updated per current guidance |

When comparing, you **cannot** equate `bcrypt cost = 12` with `Argon2id t = 3` because they measure different quantities. Even two machines running identical parameters can yield different timings, throughput, and RAM cost.

### Are Salt and Pepper Work Factors?

A **salt** is a random value unique to each hash, ensuring accounts with the same password still produce different verification records and blocking reuse of precomputed tables. Salt **does not slow down computation noticeably** in the way increasing KDF parameters does.

A **pepper** is an optional system secret stored separately from the DB. Used properly, it can prevent an attacker with only the DB from having enough data to test candidates. An extra HMAC step generally does not replace a KDF's memory/time cost. **Never lower the work factor just because a salt or pepper is present.**

## 4. Which Metrics Measure "Login Cost"?

User-perceived latency is not just Argon2id execution time. Measure **algorithm cost** and **full login-pipeline cost** separately.

| Metric | Meaning | Why is it needed? |
| --- | --- | --- |
| **KDF duration** | Time to run one `hash()` or `verify()` on a specific node | Directly checks the effect of changing the work factor |
| **Login p50 / p95 / p99** | Latency percentiles across the entire login request | Detects slow tails, especially under rising load or CPU/RAM contention |
| **Login throughput** | Successful/failed verifications processed per second under steady load | Determines cluster capacity |
| **CPU utilization** | CPU consumption at target load and during bursts | Checks safety margin for other tasks |
| **RAM peak and RSS** | Peak memory of processes/cluster when multiple KDFs are active | Critical for Argon2id and scrypt |
| **Concurrent verifications** | Number of verifications actively running at once | Estimates RAM, workers, and queuing |
| **Queue wait / timeout** | Time waiting for a KDF slot or timed-out requests | Detects overload even when individual KDF runs are fast |
| **Error / rejection rate** | Error, overload, and rate-limited request ratio | Measures anti-abuse efficacy and user experience |
| **Rehash fraction** | Fraction of successful logins needing an additional new hash | Forecasts work factor migration cost |

Measure **p50, p95, and p99**, rather than looking only at averages. A system with 100–200 ms lab KDF duration can still suffer very high login p99 due to queuing, CPU contention, GC, or RAM pressure.

Distinguish between:

- **Wall-clock latency:** elapsed time from request start to completion.
- **CPU time:** total CPU time actually spent executing the operation.
- **Peak memory:** RAM required at any instant.

With memory-hard KDFs, higher concurrency can saturate memory bandwidth and make wall-clock time much larger than in an isolated single-request test.

## 5. Estimation Formulas When Many Users Log In Simultaneously

An illustrative calculation: each Argon2id verification is configured to use **64 MiB** of memory. If **40** verifications genuinely run concurrently, the KDF portion alone can require roughly:

\[
40 \times 64 \ \text{MiB} = 2560\ \text{MiB} \approx 2.5\ \text{GiB}.
\]

That number **excludes** runtime, workers, network connections, DB drivers, caches, OS, and other allocations. It is a parameter-based estimate, not an exact RAM ceiling for every implementation.

A useful queuing rule is **Little's Law** in steady state:

\[
L \approx \lambda \times W,
\]

where:

- \(L\): average number of jobs inside the system/queue under consideration.
- \(\lambda\): average completion throughput (requests/second).
- \(W\): average residence time within that system scope (seconds).

If a steady KDF tier alone handles **50 verifications/second**, and average time inside that tier is **0.2 seconds** (excluding external waits), roughly **10 verifications on average are in flight**. At 64 MiB each, simple average KDF memory is around **640 MiB** before overhead.

**Do not treat these calculations as real-world capacity:** requests often arrive in bursts, peak concurrency exceeds averages, workers share memory, and parallel execution overhead can increase \(W\). Run sustained load tests with bursts to verify true limits.

### Example Operational Decision

Suppose the following results are **hypothetical measurements** on one machine, solely to illustrate decision-making:

| Hypothetical configuration | Standalone verify p50 | Nominal RAM per KDF | Assessment to verify |
| --- | ---: | ---: | --- |
| Argon2id A | 70 ms | 32 MiB | Lower latency, yet may miss anti-guessing targets |
| Argon2id B | 150 ms | 64 MiB | Balanced candidate; verify p95/p99 under real load |
| Argon2id C | 350 ms | 128 MiB | Raises attacker cost, yet lowers concurrency capacity |

**These values are neither benchmarks nor recommended levels.** On another machine, thread count, or under RAM contention, results can shift sharply. Do not declare B "best" without knowing resource budgets, latency targets, concurrent logins, and risk levels.

## 6. Benchmarking the Work Factor Properly

A practical process should iterate through controlled rounds:

1. **Define targets:** login latency under normal and peak load, p95/p99, throughput, concurrent verifications, and RAM/CPU budget per node.
2. **Choose algorithm and candidate set:** for new systems, typically evaluate Argon2id first; build a few configs stepping up memory, passes, and parallelism. When constrained, test scrypt/bcrypt/PBKDF2 separately.
3. **Measure KDF in isolation:** hash once, run many `verify()` iterations against that stored hash; include wrong-password cases and cases requiring new hash creation.
4. **Measure end-to-end:** from API gateway through rate limiting, DB, verification, and MFA to session issuance. Run across normal, burst, and near-limit loads.
5. **Measure on production-equivalent hosts:** matching CPU class, container settings, CPU/RAM limits, worker counts, and resource contention during live operations.
6. **Keep a safety margin:** account for login-spike attacks, node loss in the cluster, rolling updates, and co-located services sharing resources.
7. **Document config version:** algorithm name, parameters, library version, benchmark timestamp, and acceptance criteria; monitor to upgrade over time.

### Python Example Measuring Argon2id Verification Time

The snippet below uses `argon2-cffi`. It benchmarks **one illustrative configuration** and contains no real passwords. The parameters below **are not general recommendations**; re-measure in your application environment.

~~~python
# Install library: pip install argon2-cffi
import math
import statistics
import time
from argon2 import PasswordHasher
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

sample_password = "mat-khau-mau-chi-dung-cho-benchmark"
stored_hash = hasher.hash(sample_password)

# Warm-up to avoid counting initialization in measurements.
for _ in range(3):
    assert hasher.verify(stored_hash, sample_password)

measurements_ms = []
for _ in range(30):
    start = time.perf_counter()
    assert hasher.verify(stored_hash, sample_password)
    measurements_ms.append((time.perf_counter() - start) * 1000)

ordered = sorted(measurements_ms)
p95_index = math.ceil(0.95 * len(ordered)) - 1
print("median_ms:", round(statistics.median(ordered), 1))
print("p95_ms:", round(ordered[p95_index], 1))
~~~

With a small sample of 30 runs, p95 is only a **rough estimate** in a single process; more iterations and controlled test conditions are needed to draw conclusions. Never print passwords, salts, or hashes into monitoring systems. Also benchmark across **multiple concurrent processes** under representative load; sequential single-run timing reveals nothing about memory costs and queuing under real traffic.

When testing a new configuration, create a hash with that configuration and measure `verify()` on that exact record. Never use an old hash to evaluate verify duration for a new cost: standard libraries use the **cost embedded in the stored hash**.

## 7. Cost of Verifying Wrong Passwords and Resource Exhaustion Risk

Servers must process wrong passwords. An attacker can deliberately flood login requests to force the system to pay bulk KDF costs. With memory-intensive algorithms, this can become a **resource-exhaustion attack**.

Measures to combine:

| Protection layer | Effect on login cost |
| --- | --- |
| **Pre-KDF rate limiting** | Blocks most over-quota requests before spending major CPU/RAM |
| **Input size limits** | Prevents huge passwords from wasting memory or processing time; reject explicitly, never truncate silently |
| **Bounded active KDF count** | Constrains RAM and CPU per instance via a semaphore or bounded-capacity queue |
| **Timeouts and backpressure** | Prevents holding unbounded waiting requests in memory; returns appropriate responses under overload |
| **Monitoring and alerting** | Tracks queue length, p95/p99, CPU, RAM, and rate-limited request ratio |
| **MFA and anti-credential stuffing** | Reduces account takeover via exposed passwords; does not replace KDF or rate limits |

All limits must be designed to avoid **locking out legitimate users** too easily simply because an attacker intentionally submits wrong passwords. For example, hard-locking an account by username after just a few failures lets an attacker block legitimate users from logging in. Combine multiple signals, thresholds, and additional verification mechanisms.

### Should Nonexistent Accounts Run the KDF?

If an app returns much faster when a username does not exist yet takes substantial time for valid usernames, response timing can leak **account existence**. Many systems use a properly configured **dummy hash** so the failed path for nonexistent accounts performs comparable work.

However, a dummy hash also **consumes CPU/RAM** and can be exploited by sending many random usernames. Therefore, pair this design with **pre-KDF** rate limiting, concurrency controls, generic error messages, and timing tests under real load. A dummy hash alone cannot guarantee complete anti-enumeration if other branches leak timing, error codes, or distinct behaviors.

~~~text
Login request
    |
    v
Rate limit + input size validation
    |
    v
Look up user and credential status
    |
    +-- valid user --> verify against user's hash
    |
    +-- missing user --> verify against dummy hash (if required by design)
    |
    v
Issue session only when user is valid, status permits, and all auth steps pass
~~~

**Never cache a "password valid" result to skip verification on a subsequent login** if doing so lets a changed or revoked password remain accepted. Active sessions can be managed via separate sessions/tokens per revocation policy.

## 8. How Does Work Factor Affect Registration, Password Change, and Rehash?

Every **password hash creation** pays the KDF cost, not just login:

| Flow | Typical KDF count | Additional conditions |
| --- | --- | --- |
| **Registration** | One new hash computation | Check password policy; never store plaintext |
| **Login with wrong password** | Usually one verification | Return generic error and log anti-abuse signals |
| **Login with right password, no upgrade needed** | One verification | Check MFA/status, then issue session |
| **Login with right password, hash upgrade needed** | One verification **and** one new hash computation | Can nearly double KDF work for that login, depending on old/new configs |
| **Password change** | Verify old password (if policy requires) + hash new password | Check authorization, atomic update, revoke sessions per policy |
| **Forgot / password reset** | Hash new password after verifying reset token | Reset token must be random, single-use, and time-limited |

When raising cost, old hashes typically **do not auto-upgrade**: each record carries its historical parameters. For example, if an old Argon2id record uses `m=32768` and the new policy uses `m=65536`, the first verification still runs under the old record's parameters. After the password verifies correctly, the system can compute a **new hash with a fresh salt and the new cost** and update the record.

This is the **rehash on successful login** strategy. Keep in mind:

- Use the library's `check_needs_rehash()` API or equivalent mechanism.
- Manage configuration intentionally: a library changing its defaults does not always mean the new config is stronger.
- Update conditionally/by version so you do not overwrite a concurrent password change.
- Watch for aggregate cost spikes while many accounts transition; rate-limit upgrades and allocate capacity as needed.
- Never store plaintext passwords to "bulk rehash later." For long-inactive users, a password reset flow or separate transition plan may be necessary.
- If a password has been exposed, **rehashing the same password does not invalidate the old password**. That secret must be changed or revoked, and at-risk sessions handled.

Some systems handle hash upgrades synchronously inside the login path so plaintext is never kept after the request ends. Never push plaintext onto a background queue or log it merely to perform rehashing asynchronously.

## 9. Choosing a Work Factor Against a Realistic Budget

To reach a decision, operations teams can build an authentication-path budget table:

| Category | Question to answer |
| --- | --- |
| **Security requirements** | What attack vectors commonly target passwords? Are there legacy hashes or standard/compliance requirements? |
| **Experience targets** | What are maximum login p95 and p99, including network and MFA? |
| **Infrastructure** | How much CPU, RAM, and memory bandwidth does a node have? Are there cgroup/container limits? |
| **Load** | Average/peak logins per second? Are there synchronized login events, bursts, or bot waves? |
| **Abuse resilience** | What max rate of wrong requests can be handled before blocking? Is there backpressure when verifiers saturate? |
| **Hash lifecycle** | Percentage of legacy hashes needing rehash, migration timeline, and inactive-account handling? |
| **Operations** | Are SLOs, dashboards, alerts, and config rollback capabilities in place when incidents occur? |

One practical approach:

1. Start from the **recommended algorithm and minimum parameters matching the organization's current security policy**.
2. Measure several viable configurations in a production-equivalent environment.
3. Pick the strongest configuration among those tested that **still meets** p95/p99, RAM/CPU, and resilience targets under adverse scenarios.
4. Put concurrency caps, rate limits, and scaling plans in place so KDF demand never exceeds server capacity.
5. Record the configuration version alongside hashes and schedule reviews to step up gradually as hardware and risks evolve.

Never treat an illustrative latency threshold like "100 ms" or "500 ms" as a universal mandatory target. Operational numbers are only meaningful when tied to measurement conditions and SLOs.

## 10. Common Mistakes

**"Slower hashing is always better, regardless of load."** Wrong. High cost makes attackers pay more, yet it can also knock the server offline, especially when many wrong-password requests arrive at once.

**"Salt or pepper raises the work factor enough."** Wrong. Salt blocks shared precomputation; pepper adds an off-DB secret. Neither replaces a password KDF's computational and memory cost.

**"Argon2id `time_cost = 3` equals bcrypt `cost = 3`."** Wrong. Those values belong to different scales; benchmark each algorithm separately.

**"Measuring one verification on a laptop is enough."** Wrong. Measure on representative infrastructure under varied load levels and watch p95/p99, RAM, queues, and timeouts.

**"Wrong-password logins are cheap because no session is issued."** Wrong. The KDF usually still has to run to know the password is wrong; this is an attack surface for resource exhaustion.

**"Raising cost in config takes effect immediately on all stored hashes."** Wrong. Many formats embed the old cost inside each record; a safe rehash strategy is required.

**"To speed up login, replace Argon2id with SHA-256."** Wrong. Direct SHA-256 is far too fast against offline guessing and is no longer appropriate for password storage.

**"A rehashed record means the old password is invalidated."** Wrong. If the same input secret is used, that password remains valid.

## 11. Implementation Checklist

- [ ] Use an appropriate password KDF; prefer Argon2id in new systems when conditions permit.
- [ ] Generate a unique random salt per record; never omit salts for speed.
- [ ] Choose work factors based on security goals and benchmarks under representative load.
- [ ] Measure KDF time, full login pipeline p50/p95/p99, RAM, CPU, concurrency, and queue wait.
- [ ] Validate inputs and rate-limit **before** resource-intensive KDF work.
- [ ] Cap concurrent verifications, with backpressure and timeouts to protect resources.
- [ ] Use the library's verification API with the cost embedded in the hash; never generate a new salt when verifying.
- [ ] Implement a rehash path on successful login, handling concurrent updates and inactive accounts.
- [ ] Never store plaintext passwords or skip KDF via caching for performance.
- [ ] Protect online flows with TLS, MFA, generic error messages, and anomaly monitoring.
- [ ] Ensure compliance with password/passphrase policies, blocklists, and bcrypt's 72-byte limit if applicable.
- [ ] Document configurations, re-measure after host/library changes or heightened risk, and monitor rollout impact.

## 12. Self-Check Questions

1. **What primary attack type does a high work factor defend against?** It makes each password guess consume more resources, especially critical for offline guessing after password hash leaks.
2. **Why can cost not be selected solely from a single verify's duration?** Because concurrent request counts, RAM/CPU consumption, tail latency, and queuing also determine service capacity.
3. **What are Argon2id's three main cost parameters?** Memory, number of passes, and parallelism.
4. **If each KDF call uses 64 MiB, roughly how much RAM does the KDF portion need for 40 concurrent calls?** Around 2.5 GiB, excluding overhead.
5. **Does raising Argon2id configuration automatically make every existing account's hash stronger?** No; each hash keeps its stored parameters, and rehashing is required after valid verification.
6. **Why should rate limiting happen before the verify step?** To avoid paying heavy CPU/RAM costs on over-quota requests.
7. **Can a salt replace choosing a work factor?** No; salt prevents reusing precomputed tables, whereas the work factor raises the cost of each trial.
8. **If a password is compromised, is raising cost and rehashing the same password enough?** No; the old secret must be invalidated or changed and at-risk sessions handled.

**Key takeaway:** Login cost is the price a system deliberately pays to make **every password-guessing attempt more expensive**. The work factor must be measured and managed as a consumer of CPU, RAM, latency, and capacity—paired with unique salts, an appropriate password KDF, load limits, and a safe hash-upgrade process.
