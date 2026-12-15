# CPU Cost at Login: Scaling a Secure Password Hashing System

**Chapter:** Scalability  
**Topic:** CPU cost at login  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Explain why password verification is an intentionally CPU/RAM-intensive computation and its impact on login serving capacity.
2. Distinguish CPU time, wall-clock latency, memory cost, memory bandwidth, concurrency, and throughput when benchmarking Argon2id, bcrypt, scrypt, and PBKDF2.
3. Estimate required CPU cores, KDF workers, and RAM from login traffic, per-verify cost, and target utilization.
4. Design bounded KDF worker pools, semaphores, bounded queues, backpressure, and timeouts to prevent resource exhaustion during login spikes.
5. Place rate limits and admission control before running a KDF, combining account/source/global/tenant limits and password spraying detection.
6. Understand the additional cost of signup, password reset, password change, and rehash on login compared to normal verification.
7. Choose work factors by benchmarking on real infrastructure, tracking p95/p99, RAM, CPU throttling, and concurrency; never automatically lowering cost when the system is under attack.
8. Implement scale-out, autoscaling, and a uniform rollout policy without creating rehash loops, downgrades, or incompatible nodes.
9. Build useful telemetry without logging passwords, encoded verifiers, salts, peppers, or tokens.

## 1. Why Is CPU Cost Part of Login Design?

Password hashing intentionally makes every password guess more expensive. If only a fast hash function like single-round SHA-256 were used, an attacker could test massive numbers of candidates once they obtain the database verifiers. Password KDFs such as Argon2id, scrypt, bcrypt, and PBKDF2-HMAC introduce a higher work factor to increase the cost of each offline guess.

The same computation that the attacker must pay for must also be performed by the server when verifying a login:

~~~text
User submits password
        ↓
Auth service reads stored verifier
        ↓
KDF verify(candidate, stored verifier)
        ↓
Match / mismatch result
        ↓
MFA, risk policy, and session issuance
~~~

Therefore, two goals must be balanced:

- **Security:** each candidate must be expensive enough to make offline guessing costly.
- **Availability:** legitimate logins continue to be served within latency, CPU, RAM, and infrastructure cost limits.

If the work factor is chosen too low, password verifiers are easier to guess if the database is leaked. If the cost exceeds operational capacity, legitimate login volume or an online guessing campaign can saturate CPU/RAM and prevent users from logging in.

**CPU cost is not a reason to turn password hashing into a fast hash.** It is a budget that must be measured, bounded, and scaled alongside other layers of defense.

## 2. Distinguishing CPU Time, Latency, and Throughput

Three metrics are commonly confused:

| Concept | Meaning | Operational Question |
| --- | --- | --- |
| **CPU time** | Actual CPU execution time spent on one KDF operation | How many CPU-seconds does one verify consume? |
| **Wall-clock latency** | Elapsed time from start to result | How long must the user wait? |
| **Throughput** | Number of verify operations completed per unit time | How many verifies/second can one instance serve? |
| **Concurrency** | Number of KDF operations running simultaneously | How much RAM/CPU is held concurrently? |
| **Queue time** | Wait time before a KDF is assigned a worker | Is the system already congested before computation starts? |
| **Memory footprint** | Memory used by one KDF operation and runtime | How many KDF operations can run concurrently safely? |
| **Memory bandwidth** | RAM read/write speed while the KDF operates | Might the CPU stall waiting for memory data instead of executing instructions? |

### CPU Time vs. Wall-Clock Latency

A KDF operation running in 200 ms wall-clock time does not necessarily consume only 0.2 CPU-seconds:

- If it uses only a single core almost continuously, CPU time may approximate wall time.
- If the library uses multiple threads, total CPU time can exceed wall time.
- If the process experiences CPU throttling or waits on memory bandwidth, wall time can increase even though algorithmic work stays unchanged.
- When many requests contend for CPU, individual request latency rises due to scheduling wait.

Therefore, a benchmark that only records "hash takes 200 ms" is insufficient for sizing. You must measure **wall latency, CPU consumption, peak memory, and throughput under concurrency**.

### Why Measuring Only Averages Is Dangerous

A system can have good p50 login latency while having a very high p99 due to queueing, throttling, or contention. Users at the median see normal behavior, yet a subset of requests waits several seconds. For login, p95/p99 directly affect user experience, retry behavior, and the system's potential for self-amplifying load.

## 3. How CPU Cost Differs Across the Four Password KDFs

Cost numbers cannot be compared directly across algorithms. Each KDF has a different work and resource model.

| KDF | Key Parameters | Resource Impact | Scaling Characteristics |
| --- | --- | --- | --- |
| **Argon2id** | m, t, p | CPU, RAM, and memory bandwidth | Concurrency must be bounded by both CPU and RAM |
| **scrypt** | N, r, p | Significant CPU and RAM | Peak memory may determine concurrency |
| **bcrypt** | cost | Primarily CPU; work grows roughly as a power of two of cost | CPU saturation at high concurrency |
| **PBKDF2-HMAC** | iterations, PRF | Primarily CPU | Increasing iterations makes verification more CPU-expensive |

### Argon2id

- m is the memory cost, typically expressed in KiB in PHC strings and common APIs.
- t is the time cost / number of passes.
- p is parallelism.
- Increasing m/t increases cost and execution time; p affects how work is partitioned.
- Memory-hardness makes RAM and memory bandwidth critical components of capacity planning.

Do not assume increasing p increases security linearly or always improves throughput. Parallelism can introduce thread contention and CPU scheduler pressure. The entire m/t/p tuple must be benchmarked.

### scrypt

- N is the CPU/memory cost parameter.
- r is the block-size parameter.
- p is the parallelization parameter.
- A commonly used core memory estimate is roughly 128 × N × r bytes, excluding all overhead.
- N/r/p must be validated before verification so an anomalous record cannot force the process to allocate unbounded RAM.

scrypt can become a memory bottleneck before CPU reaches 100%, depending on configuration and host hardware.

### bcrypt

- Cost is typically stored in the encoded hash.
- Increasing cost by 1 typically roughly doubles the core work within the same implementation.
- It is a CPU-intensive KDF; many concurrent verifies can exhaust CPU.
- Legacy implementations may limit input to 72 bytes; increasing cost does not fix truncation issues.

### PBKDF2-HMAC

- Iterations is the main loop count.
- The PRF, such as HMAC-SHA-256, is part of the scheme.
- Increasing iterations typically increases CPU work roughly proportionally in the same environment.
- PBKDF2 is not a memory-hard KDF like Argon2id/scrypt; do not assume it has the same GPU/ASIC resistance properties.

**A benchmark must use the exact library/provider, version, input profile, and parameters used in production.** Do not take a bcrypt cost number and compare it directly against Argon2id m/t or PBKDF2 iterations.

## 4. How Many KDF Operations Does Each Login Request Consume?

A typical login flow may run only one KDF verify if the record is valid and the password matches or mismatches. However, some requests can trigger additional work:

| Flow | Typical KDF Work |
| --- | --- |
| Login with wrong password | One verify |
| Login with right password, current hash | One verify |
| Login with right password, hash needs upgrade | One verify + one new hash generation |
| Signup | One hash generation |
| Password change | Verify current password + generate new hash |
| Password reset | Typically one new hash generation after recovery is verified |
| Rehash on login | One verify + one target hash |
| Non-existent account | May run no KDF or use a dummy verifier per anti-enumeration design |

**Rehash on login can nearly double the KDF work in that request** because the system both verifies the old verifier and computes a new verifier. DB/CAS time, MFA, and session issuance also add to login latency.

Do not push plaintext passwords into a background queue to "rehash later." If you want to compute a new hash for the same password, you must use the verified candidate password within the secure request scope; do not store passwords in queues, temporary databases, or logs.

## 5. Capacity Model: From Login Rate to CPU Cores

An initial estimate for CPU capacity:

~~~text
CPU cores needed for KDF
≈ login_verifies_per_second
  × CPU_seconds_per_verify
  ÷ target_CPU_utilization
~~~

This is an approximate model for sizing and does not replace load testing. You must also account for signup, reset, password change, rehash, and other CPU tasks.

### Hypothetical Example

Suppose a benchmark on a production-equivalent instance shows:

- 60 verifies per second at peak.
- Each verify consumes 0.12 CPU-seconds on average.
- The operations team wants KDF to use at most 65% of CPU capacity to leave headroom for other tasks.

Estimate:

~~~text
CPU demand = 60 × 0.12 = 7.2 CPU-seconds/second

Approximate cores needed:
  7.2 / 0.65 ≈ 11.1 cores
~~~

This is **CPU capacity for KDF alone**, before accounting for the web server, DB client, TLS, MFA, logging, runtime overhead, and operating system. If a container is limited to 8 vCPU, this configuration lacks sufficient headroom under those assumptions.

### Be Careful With Units

- 1 CPU-second/second equals continuous utilization of one core.
- 8 vCPU does not mean the process always runs on 8 dedicated physical cores; container/cgroup quotas and shared hosts can affect performance.
- If the KDF uses multiple threads, CPU-seconds can exceed wall time.
- Benchmarks must measure CPU time or corresponding CPU utilization, not just wall latency.

## 6. Argon2id/scrypt Capacity Is Also Bounded by RAM

With memory-hard KDFs, calculating CPU cores alone is not enough.

~~~text
KDF memory budget
= total container memory
  − baseline application memory
  − DB/cache/other workload memory
  − safety margin

Max concurrent KDF by memory
≈ floor(KDF memory budget / measured peak memory per KDF)
~~~

### Hypothetical Example

- Container has 2 GiB of RAM.
- App runtime, connection pools, and other workloads use about 700 MiB at peak.
- The operations team reserves a 300 MiB safety margin.
- Remaining KDF budget is about 1 GiB.
- One Argon2id verify is configured with memory_cost 64 MiB, but measured peak per verify after overhead is 72 MiB.

RAM-based estimate:

~~~text
floor(1024 MiB / 72 MiB) = 14 concurrent KDF
~~~

The number 14 is only a **preliminary RAM ceiling**. CPU cores, memory bandwidth, the scheduler, and latency SLOs may force actual concurrency to be much lower. Do not open 14 workers solely because division yields 14.

~~~text
KDF concurrency limit
≤ min(
    CPU-based concurrency budget,
    RAM-based concurrency budget,
    latency/SLO budget,
    configured safety cap
)
~~~

If using bcrypt/PBKDF2, CPU may be the first limit hit. With Argon2id/scrypt, RAM/memory bandwidth can also be the limit. You must measure on the actual workload.

## 7. Queueing: When Logins Arrive Faster Than Verify Capacity

Suppose a service can complete 40 verifies/second, but during a traffic spike 100 requests/second require KDF. Requests exceeding capacity will have to wait or be rejected.

~~~text
Incoming KDF requests: 100/s
Service capacity:        40/s
Difference:              60/s
~~~

If the queue is unbounded, the number of waiting requests can grow continuously. This causes:

- Login latency to increase.
- Request timeouts and retries to increase.
- Memory to be held by many waiting requests.
- The worker pool to be occupied by invalid traffic.
- Legitimate users to struggle to log in.
- Even after load subsides, the backlog can continue to slow the system down.

### Little's Law

A useful relationship in a stable system:

~~~text
L = λ × W
~~~

Where L is the average number of requests in the system within the measurement boundary, λ is the average throughput (requests/second), and W is the average time a request spends in the system.

For example, if the KDF service processes 30 requests/second and each request spends an average of 0.2 seconds in the system:

~~~text
L = 30 × 0.2 = 6 requests
~~~

If latency increases to 1 second at the same throughput:

~~~text
L = 30 × 1 = 30 requests
~~~

This formula applies when the system is in steady state and measured at the proper boundary. When a queue is growing without bound, do not use it to claim steady-state capacity.

### Queues Must Be Bounded

- Set a max queue length.
- Set a queue wait timeout.
- Apply rejection/backpressure when overloaded.
- Do not retain request bodies or plaintext passwords longer than necessary.
- Release semaphores and buffers when requests are cancelled.
- Avoid aggressive automatic retries on the client.

**An unbounded queue creates no additional capacity.** It only turns transient overload into prolonged latency and resource exhaustion.

## 8. KDF Worker Pool: Explicit Concurrency Limits

Do not let every HTTP request spawn an unbounded thread/process to run a password KDF.

~~~text
HTTP request
  → validate size / rate limit
  → acquire KDF slot
  → bounded KDF worker pool
  → verify/hash
  → release slot
  → continue auth flow
~~~

| Component | Role |
| --- | --- |
| **Worker pool** | Limits the number of KDF operations running simultaneously |
| **Semaphore** | Grants entry to KDF according to the concurrency cap |
| **Bounded queue** | Limits the number of waiting requests |
| **Timeout** | Prevents requests from waiting indefinitely |
| **Cancellation cleanup** | Releases slots when clients disconnect or time out |
| **Admission control** | Blocks traffic before entering the KDF queue |
| **Per-tenant quota** | Prevents one tenant from consuming all KDF capacity |
| **Metrics** | Tracks in-flight count, queue depth, wait time, and rejections |

A semaphore is only scoped to a process/pod if created locally. If there are 10 pods, each allowing 8 concurrent KDFs, the whole system can run up to 80 KDF operations simultaneously.

Therefore, sizing must account for **total replicas × per-instance limit**, as well as autoscaling and scale-in. Do not assume a local semaphore automatically creates a global limit.

## 9. Rate Limiting Must Happen Before KDF

If the system only increments counters after a password verification fails, an attacker can still send thousands of concurrent requests and force the server to run thousands of KDF operations before being blocked.

~~~mermaid
flowchart TD
    A["POST /login"] --> B["Validate request size"]
    B --> C["Source/global admission"]
    C --> D["Resolve account identity"]
    D --> E["Atomic account/tenant attempt budget"]
    E --> F{"Allowed?"}
    F -->|No| X["Throttle / generic rejection"]
    F -->|Yes| G["Validate verifier scheme and cost bounds"]
    G --> H["Acquire bounded KDF slot"]
    H --> I["Run password KDF verify"]
    I --> J{"Password matches?"}
    J -->|No| Y["Generic failure + telemetry"]
    J -->|Yes| K["MFA, account and risk policy"]
    K --> L["Issue session only if current state is valid"]
~~~

Limit layers should include:

- Source/IP/device signals.
- Account-level attempt budget.
- Global KDF admission.
- Tenant/client budgets in multi-tenant systems.
- Risk-based step-up and bot detection.

Do not rely solely on hard per-account lockouts: an attacker can intentionally lock out a victim's account. Rate limits should balance mitigating online guessing against lockout denial of service.

**Rate limiting does not prevent offline guessing.** A database dump lets the attacker test passwords on their own hardware. KDF cost does not replace online admission control; these two layers address different threat models.

## 10. Non-Existent Accounts and Dummy KDF

Some applications run a dummy KDF operation for non-existent usernames to reduce the timing difference between an existing account with a wrong password and a non-existent account. This anti-account-enumeration technique can be useful, but it also makes every request with a random identifier consume CPU/RAM.

Considerations before applying:

1. Use only a pre-generated dummy verifier created under a valid KDF policy; do not generate a new one per request.
2. Never put the dummy verifier or password into logs.
3. Apply source/global admission before running the dummy KDF.
4. Bound concurrency and queueing just like any other verify operation.
5. Evaluate timing across the entire flow; a dummy KDF does not automatically guarantee identical timing.
6. If the backend/KMS/DB fails, do not fall back to a weak authentication path.
7. Ensure the dummy verifier can never be used as a credential for a real account.

You may choose not to run a dummy KDF if it does not fit your threat model or capacity, but you must evaluate response timing, messages, and rate limiting to reduce enumeration.

**Do not run an unbounded expensive KDF for every random username just to equalize timing.**

## 11. Validate Cost Metadata Before Calling KDF

Encoded verifiers carry metadata needed for verification:

- Argon2id: variant, version, m/t/p.
- bcrypt: prefix and cost.
- scrypt: N/r/p.
- PBKDF2: PRF and iterations.

If a record is corrupted or tampered with, the metadata could request an excessive amount of resources. A single login request could trigger a KDF DoS even before a password mismatch is determined.

Before verifying:

1. Enforce a size limit on the encoded verifier.
2. Parse the format using a reviewed library/adapter.
3. Allow only schemes/variants/versions on an allowlist.
4. Check that the cost falls within the approved range/tuple for each legacy profile.
5. Compute or estimate resource bounds appropriate for the provider.
6. Only then invoke the KDF.
7. If the record exceeds limits, fail closed and log a controlled error code.

Do not modify m/t/p, bcrypt cost, scrypt N/r/p, or PBKDF2 iterations in the stored string and proceed to verify. The digest was computed with the original parameters; altering metadata will not recompute the verifier.

Separate two policy sets:

~~~text
VERIFY ALLOWLIST:
  permitted legacy schemes/costs within resource caps

CREATE POLICY:
  current benchmarked scheme + cost
~~~

An old bcrypt hash may need verification during migration, while new signups only create Argon2id. Do not allow old nodes to generate hashes under an outdated policy after the target has been upgraded.

## 12. How Does Rehash on Login Increase Load?

Suppose an account is using an older bcrypt cost and is upgraded to the current Argon2id policy.

~~~text
One login needing upgrade:
  1 × verify old bcrypt
  1 × hash new Argon2id
  1 × CAS credential update
~~~

Meanwhile, an already-current account needs only one verify. When many legacy accounts log in simultaneously, **rehash traffic creates additional load** right when the system is already handling logins.

Impacts:

- CPU work increases because both verification and hashing occur.
- Argon2id/scrypt may need additional RAM for the new hash.
- DB writes increase due to verifier/revision updates.
- CAS conflicts can cause completed KDF work not to be committed.
- Rehash loops between nodes running different policies can cause an account to continuously re-hash.
- p95/p99 latency increases compared to logins not needing an upgrade.

Controls:

- Rehash only after password verification succeeds and policy requirements are met.
- Use a uniform target policy across all nodes.
- Cap rehash within the shared KDF worker budget.
- Track legacy ratio and rehash successes/conflicts.
- Optionally throttle rehash during rollout/canary according to policy.
- Use CAS so a concurrent password change/reset is not overwritten.
- Never send plaintext passwords to a background queue.

**You cannot one-way upgrade every account's verifier via a batch job that only has old hashes.** You need a verified candidate password or a new password-setting workflow.

## 13. Signup, Reset, and Password Change Also Consume KDF Capacity

Capacity planning based solely on login rate will underestimate load.

~~~text
Total KDF demand =
  login verify
  + signup hash
  + password change verify/hash
  + password reset hash
  + opportunistic rehash
  + approved recovery flows
~~~

| Request | KDF Work | Characteristics |
| --- | --- | --- |
| Login wrong password | Verify | Can be generated in bulk by attackers |
| Login right password, current | Verify | Legitimate traffic |
| Login right password, legacy | Verify + hash | Additional rehash load |
| Signup | Hash | Can spike during campaigns |
| Password change | Verify old + hash new | Requires authentication and transaction |
| Password reset | New hash | Can spike during incidents |
| Recovery with new password | New hash after recovery validation | Flow must be protected |

You can assign separate budgets/priorities for interactive login, password change/reset, signup, and opportunistic rehash. Do not let background rehash starve workers and prevent users from logging in. Nor should you drop security-critical resets just because the login queue is busy; clear priority and admission policies are needed.

## 14. Benchmark Work Factors on the Right Environment

Do not choose a cost based only on a developer laptop, outdated documentation, or a popular number found online.

The benchmark environment should match production:

- CPU architecture/model and vCPU count.
- Container/cgroup CPU quota and memory limit.
- Available RAM and memory bandwidth.
- Runtime, OS, native library, and version.
- Actual KDF parameters.
- Worker count and concurrency.
- DB/network/MFA overhead if measuring full login.
- Background traffic and CPU contention levels.
- Different regions/node classes if infrastructure is heterogeneous.

Metrics to measure:

| Metric | Purpose |
| --- | --- |
| Verify wall latency p50/p95/p99 | Login experience |
| Hash wall latency p50/p95/p99 | Signup/reset/rehash |
| CPU-seconds per verify/hash | Core sizing |
| Peak RSS/working set | RAM limits |
| Memory bandwidth/cache pressure if measurable | Understand memory-hard bottlenecks |
| KDF/s throughput | Actual capacity |
| Queue wait time | Detect worker pool congestion |
| KDF in-flight | Concurrency |
| CPU throttling | Container quota enforcement |
| Timeout/error rate | Serviceability |
| Full login latency | Measure DB/MFA/session end-to-end |

Test multiple load levels:

1. Warm up libraries and runtime.
2. Measure single-request baseline.
3. Measure concurrency at 2, 4, 8, and levels suited to infrastructure.
4. Measure sustained load over a sufficient duration.
5. Measure short bursts and queue recovery.
6. Measure mixed traffic: current verify, legacy verify, rehash, signup/reset.
7. Test CPU throttling and memory pressure.
8. Test lower-spec nodes/regions.
9. Measure p95/p99, not just mean.
10. Record configuration, hardware, library versions, and benchmark date.

Use synthetic accounts/passwords in authorized environments. Do not run disruptive load tests against production without authorization and a plan.

## 15. Choosing Work Factors Based on Security Target and Capacity Budget

Cost selection process:

1. Choose a scheme aligned with policy, typically favoring Argon2id when supported by the environment.
2. Identify current security guidance and the threat model.
3. Select candidate parameter tuples.
4. Benchmark CPU/RAM/latency on production-like hardware.
5. Determine concurrency caps and global capacity.
6. Test bursts, p95/p99, and KDF DoS behavior.
7. Select a configuration meeting security requirements and SLOs.
8. Record an explicit target policy version.
9. Roll out verification capability first, creation policy second.
10. Re-benchmark periodically as infrastructure and threat models evolve.

Do not automatically lower cost when CPU is high:

~~~text
if cpu_usage > threshold:
    lower_argon2_memory_and_time_cost()
~~~

This is an anti-pattern because it weakens security posture right when an attacker may be generating load. When CPU is high, prioritize rate limits/admission control, concurrency/queue bounds, policy-compliant capacity scaling, anomalous traffic analysis, and query/network/runtime optimization.

**Do not turn overload into an automatic mechanism for downgrading password hashing standards.**

## 16. Autoscaling: Expanding Capacity Without Creating Rehash Loops

A KDF service or auth service can scale out when CPU/queue rises. However, autoscaling must understand the workload's nature:

- Argon2id/scrypt can hit RAM limits before CPU.
- CPU utilization can rise due to legitimate traffic or an attack.
- New nodes must use the same target policy.
- Scale-out does not eliminate replication lag, KMS outages, or DB bottlenecks.
- Scale-in can drain/cancel worker pools actively processing KDFs.

Autoscaling signals can combine:

- CPU utilization and throttling.
- KDF queue depth/wait time.
- In-flight KDF count.
- Memory pressure/RSS.
- Login throughput and error rate.
- p95/p99 latency.
- Admission rejection rate.

Do not scale on a single average metric. Use cooldowns, min/max replicas, warm-up, and protection against flapping.

Autoscaling does not replace rate limiting. An attacker can send enough traffic to trigger continuous scale-out, inflating cloud costs without resolving password guessing. Admission control must operate before KDF.

### Safe Scale-In

- Stop accepting new KDF work on nodes preparing to drain.
- Let in-flight requests finish within a deadline.
- Do not retain candidate passwords in durable queues.
- Handle timeouts/cancellation and release workers properly.
- Ensure retiring nodes do not continue writing password hashes under an old policy.
- Monitor in-flight count and queues before termination.

## 17. Multi-Tenant Fairness and Noisy Neighbor

In a multi-tenant system, one tenant can generate many login attempts and consume most of the KDF capacity.

Useful mechanisms:

- Per-tenant rate budgets.
- Per-account/source limits.
- Global KDF concurrency cap.
- Fair queueing or weighted scheduling.
- Tenant-level usage/alerts.
- Quotas for signup/reset campaigns.
- Risk-signal-based admission.

Client or tenant configuration must never arbitrarily supply m/t/p, bcrypt cost, scrypt N/r/p, or PBKDF2 iterations per login. Costs come from validated stored verifiers; creation policies are server-managed.

If tenants are allowed to choose different security profiles, those profiles must be approved and benchmarked. Do not allow one tenant to request an extreme cost that exhausts shared resources.

Fairness must never lower a tenant's security. Adjust quotas/admission or capacity according to the service model while keeping KDF policies within approved bounds.

## 18. Graceful Degradation When KDF Capacity Is Saturated

When the queue is full or the worker pool has no slots left, the application must behave explicitly.

| State | Recommended Behavior |
| --- | --- |
| KDF slot available, valid request | Run verification |
| Queue within bounds | Wait up to defined deadline |
| Queue full | Controlled backpressure/rejection |
| CPU/RAM exceeds budget | Temporarily reject or throttle |
| KMS/pepper unavailable | Fail closed; do not omit pepper |
| Verifier cost exceeds cap | Block before KDF; recovery/manual handling |
| Authoritative DB unavailable | Do not authenticate against stale records if freshness cannot be proven |
| MFA provider unavailable | Do not issue a full session solely because the password matched |
| Rehash target unavailable | May defer rehash per policy, but never switch to a weak KDF |

If the service rejects due to overload, internal telemetry must distinguish PASSWORD_MISMATCH, THROTTLED, KDF_CAPACITY_EXHAUSTED, KDF_BACKEND_ERROR, PEPPER_UNAVAILABLE, and INVALID_VERIFIER_FORMAT. Public responses may be generic to reduce enumeration, but never log every failure condition as a wrong password.

If the Argon2id backend fails or the queue is full, do not verify using single-round SHA-256(password) or drop the pepper. That is an authentication downgrade. Returning temporary unavailability is safer than opening a weak authentication path.

## 19. Rehash Budget: Preventing Migration From Consuming All CPU

When most accounts are still on legacy hashes, opportunistic rehash can create burst workloads.

Track:

- Verifier counts by scheme/cost bucket.
- Legacy login rate.
- Rehash attempts/successes/conflicts.
- CPU-seconds spent specifically on rehash.
- Queue wait of regular logins vs. rehashes.
- Number of accounts repeatedly rehashed due to policy drift.

One option is separating admission classes:

~~~text
Interactive verify:
  high priority, protected capacity

Interactive password change/reset:
  priority per security policy

Opportunistic rehash:
  runs only after valid verify, bounded by budget
~~~

If deferred, defer only the creation of the new verifier under an approved process; never store candidate passwords for later processing. If a rehash finishes computing but the credential revision has changed, CAS fails. Do not re-run KDF or issue an unconditional UPDATE just to "finish migration."

## 20. Python: Bounded KDF Executor (Architectural Pattern)

The snippet below illustrates bounding workers and queueing for a KDF task. This is an **architectural pattern**, not a complete login service. Adapt it to your actual runtime, KDF library, framework, and cancellation semantics.

~~~python
import asyncio
from concurrent.futures import ThreadPoolExecutor

KDF_WORKERS = 6
KDF_QUEUE_LIMIT = 12

executor = ThreadPoolExecutor(max_workers=KDF_WORKERS)
admission = asyncio.Semaphore(KDF_WORKERS + KDF_QUEUE_LIMIT)

class KdfBusy(Exception):
    pass

async def run_kdf_bounded(kdf_function, *args):
    try:
        await asyncio.wait_for(admission.acquire(), timeout=0.05)
    except asyncio.TimeoutError:
        raise KdfBusy("KDF capacity is busy")

    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            executor,
            lambda: kdf_function(*args),
        )
    finally:
        admission.release()
~~~

### Limitations to Understand

- The semaphore above limits only a single process.
- With 8 pods and 6 workers/pod, total maximum workers can reach 48, before autoscaling.
- ThreadPoolExecutor has an internal queue; admission must cap total running plus waiting requests.
- Coroutine cancellation does not necessarily stop a native KDF running in a thread. Production code must track completion so slots are not released prematurely while the worker is still running.
- Each KDF needs its own memory budget; do not configure thread counts alone.
- Do not retain plaintext passwords in durable queues, databases, or logs.
- Exceptions must be mapped to error codes; do not print passwords/hashes.

Rate limits and metadata bounds must run before the executor. If a KDF slot is rejected, do not record it as a password mismatch.

## 21. Node.js: Do Not Block the Event Loop With Heavy KDFs

In Node.js, CPU-intensive tasks or native KDFs can affect the event loop if invoked synchronously/blocking. Depending on the package, native addons may use the libuv thread pool or a custom mechanism; read the documentation of your library and run real benchmarks.

Principles:

- Use asynchronous APIs when supported by the provider and understand the thread pool it uses.
- If using worker threads or a process pool, bound the worker count.
- Do not spawn a new Worker per request without a cap.
- Bound queue size and timeouts.
- Measure event loop lag, worker utilization, CPU, and RSS.
- Avoid letting a single shared pool for heavy tasks starve other I/O tasks.

~~~javascript
// Pseudocode: KdfPool is an application-managed bounded component.
async function login(request, services) {
  await services.admission.checkSourceAndAccount(request);

  const credential =
    await services.securityStore.readAuthoritativeCredential(request.accountId);

  services.verifierPolicy.validateFormatAndCost(credential);

  const matched = await services.kdfPool.run(
    () => services.passwordVerifier.verify(
      credential,
      request.password
    )
  );

  if (!matched) {
    return services.responses.genericFailure();
  }

  // MFA, account status, version check, and session policy continue here.
  return services.auth.completeAccordingToPolicy(request, credential);
}
~~~

Pseudocode does not define real Node.js or KDF library APIs. Never log requests, passwords, credential objects, or raw exceptions.

## 22. Distributed Scaling: Local Semaphores Are Not Global Capacity

A cluster with multiple instances:

~~~text
Load balancer
  ├─ Auth pod A: 6 KDF workers
  ├─ Auth pod B: 6 KDF workers
  ├─ Auth pod C: 6 KDF workers
  └─ Auth pod D: 6 KDF workers

Total concurrent capacity is approximately 24 workers
if all pods are operating under full load.
~~~

If the autoscaler scales from 4 to 12 pods, KDF concurrency can triple. This increases throughput but also increases pressure on the DB, KMS, CPU quota, and cluster memory.

You must manage:

- Per-pod concurrency.
- Maximum total replicas.
- Tenant/global rate budgets.
- Cluster-wide KDF CPU/RAM budgets.
- KMS request limits if pepper lookups call KMS.
- DB read/write capacity.
- Region routing and failover.
- Uniform policy version.
- Deployment/scale-in drain behavior.

A global distributed semaphore can add latency and a central dependency. You can use per-shard/tenant quotas, per-pod caps, and bounded autoscaling. Choose a design based on your threat model and topology. What you must never do is assume local semaphores limit the entire system.

## 23. Consistency and CPU Cost: Do Not Use Stale Replicas to Save CPU

A flawed optimization is caching credential verifiers or reading from eventually consistent replicas solely because the primary is overloaded.

That can allow an old password to still verify after the user has changed/reset their password. The KDF executes accurately against the old verifier, yet the system issues a session based on stale security state.

Separate two questions:

- **Capacity:** Does the server have enough resources to run the KDF?
- **Consistency:** Are the verifier and account security state current?

CPU optimization must never weaken the authentication source of truth. If the authoritative store is unavailable or freshness cannot be proven, enter a safe degraded mode rather than falling back to an old replica.

If caching encoded verifiers:

- Caching adds another copy of credential material requiring ACLs/retention controls.
- Cache invalidation must be versioned.
- TTLs do not guarantee old passwords cannot be used during the stale window.
- Never log cache keys/values containing verifiers.
- Session issuance must check secret/session versions per policy.

Capacity can be improved via query/index/network optimization and worker sizing without abandoning freshness guarantees.

## 24. Telemetry for CPU Cost and Login Scaling

Measure resource usage without recording secrets.

| Metric | Meaning |
| --- | --- |
| auth_kdf_cpu_seconds_total | Total KDF CPU time |
| auth_kdf_verify_duration_seconds | Verify wall latency |
| auth_kdf_hash_duration_seconds | Latency to generate a new verifier |
| auth_kdf_inflight | Number of running KDF operations |
| auth_kdf_queue_depth | Number of waiting requests |
| auth_kdf_queue_wait_seconds | Time spent waiting for a worker |
| auth_kdf_rejected_total | Admission/capacity rejections |
| auth_kdf_memory_pressure | RAM pressure level |
| auth_kdf_worker_utilization | Worker pool utilization |
| auth_login_attempts_total | Logins by outcome |
| auth_password_rehash_total | Rehash attempts/successes/conflicts |
| auth_policy_drift_total | Nodes with a differing target policy |
| auth_rate_limit_denied_total | Requests blocked before KDF |
| auth_kdf_backend_errors_total | Provider/library errors |
| auth_session_issuance_total | Sessions issued/denied by policy |

Names are examples; follow the naming conventions and metric types of your actual platform.

You may use bounded labels such as scheme, policy version, outcome, region, and cost bucket. Never use passwords, encoded hashes, salts, peppers, raw emails, account IDs, or tokens as metric labels.

Useful alerts:

- KDF queue growing continuously.
- p95/p99 verify latency exceeding SLO.
- High CPU throttling or RAM pressure.
- Anomalous increase in KDF rejections.
- A single tenant consuming a large share of capacity.
- Sudden spike in rehash rate after a rollout.
- Some nodes running an outdated policy version.
- Increase in KMS/pepper latency or errors.
- Login failures rising alongside DB/replica lag.

Do not lump throttled/backend errors into password mismatch. Public responses may be generic; internal telemetry must categorize accurately.

## 25. Load Testing: Test Both Legitimate Load and Simulated Attack Traffic

A single benchmark does not show how the system handles login peaks.

| Scenario | Objective |
| --- | --- |
| Login current hash, steady load | Baseline verify throughput |
| Login legacy hash | Measure old verifier cost |
| Login with rehash | Measure verify + create + DB CAS |
| Signup burst | Measure hash creation capacity |
| Password reset campaign | Measure new hash and recovery load |
| Simulated password spraying | Verify source/global limiters |
| Single account tried repeatedly | Verify account budget and lockout policy |
| Many accounts from one source | Verify source limits |
| Single tenant burst | Verify fairness |
| Cost metadata exceeding bounds | Confirm rejection before KDF |
| KDF pool full | Bounded queue and backpressure |
| CPU throttled | p95/p99 and graceful degradation |
| Memory pressure | No OOM at high Argon2id/scrypt concurrency |
| Slow KMS | Pepper failure does not downgrade |
| Slow DB primary | Auth-critical read behavior |
| Pod scale-out | Total concurrency and uniform policy |
| Pod scale-in | Worker drain and cancellation |
| Client disconnect | Slot cleanup, no leaked tasks |
| Region failover | Consistency and KDF capacity post-failover |

Results to record:

- Request rate offered/accepted/rejected.
- Verify/hash throughput.
- CPU time per operation.
- p50/p95/p99 full login latency.
- Queue depth/wait time.
- In-flight KDF count.
- RSS/working set.
- CPU throttling.
- Error/timeout rate.
- KDF policy distribution.
- Rehash/CAS outcomes.

Use synthetic accounts and dummy passwords, never production credential dumps. Run in authorized environments with safeguards so real systems are not disrupted.

## 26. Rollout Plan for a New Work Factor

A KDF cost change can increase resource usage immediately for signup/reset, and gradually for login as hashes are upgraded.

### Phase A — Benchmark and Prepare

- Select target scheme/parameters.
- Benchmark on production instance classes.
- Calculate CPU/RAM budgets and concurrency.
- Test peak traffic and KDF DoS.
- Ensure all necessary auth nodes can verify the new format.
- Add metrics and alerts.

### Phase B — Create New Verifiers

- Signup/password change/reset begin generating hashes under the target policy.
- Prevent old nodes from writing hashes under the old policy.
- Monitor error rates, latency, and resource pressure.
- Keep legacy verification within a bounded allowlist.

### Phase C — Rehash on Successful Login

- Enable canary by percentage or an appropriate account group.
- Rehash only after successful verification.
- Cap rehash capacity.
- CAS update by verifier revision.
- Monitor rehash successes/conflicts and loops.

### Phase D — Completion

- Track remaining legacy verifiers.
- Have a process for dormant accounts.
- Sunset legacy schemes once a recovery plan is in place.
- Update benchmarks periodically.
- Record a uniform policy version across all nodes.

If node A creates Argon2id m=65536,t=3 and node B creates m=32768,t=3, the two nodes can continuously flag each other's hashes as needing an upgrade. That wastes CPU and creates write churn. **Verify-first, create-later** and a uniform target policy prevent rehash loops.

## 27. High Cost Does Not Equal Secure Login Without Other Layers

KDF cost protects primarily against offline guessing from leaked verifiers. Online logins still face risks:

- Password spraying.
- Credential stuffing with leaked passwords.
- Phishing.
- Session theft.
- MFA fatigue or recovery abuse.
- Account enumeration.
- KDF resource exhaustion.
- Stale credential reads.
- Reset-token replay.

Combine password policies/blocklists, MFA/passkeys, rate limiting, abuse detection, session issuance/revocation, TLS, KDF concurrency/resource bounds, credential DB access controls, and backup security.

Do not cite high Argon2id cost to claim credential stuffing is solved. If an attacker knows the right password, a single verification will still succeed; MFA/risk controls make the difference.

## 28. Anti-Patterns When Scaling CPU Cost

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Choosing cost based only on developer laptop | Production latency/CPU differs | Benchmark production-like hardware |
| Measuring only mean latency | Hides p95/p99 and queueing | Measure latency distribution |
| Letting each request spawn unbounded threads | CPU/RAM exhaustion | Bounded worker pool |
| Unbounded queue | Backlog and latency grow continuously | Queue cap + timeout |
| Rate limiting after KDF | Attacker still consumes KDF before being blocked | Admission before KDF |
| Limiting only per account | Broad password spraying | Source/global/tenant limits |
| Treating local semaphore as global | Total concurrency scales by pod count | Calculate cluster-wide |
| Sizing CPU only, ignoring RAM | Argon2id/scrypt causes OOM | CPU + memory budget |
| Increasing Argon2id p to be "stronger" | Can cause contention without linear security gain | Benchmark m/t/p tuple |
| Comparing bcrypt cost to PBKDF2 iterations | Misinterprets parameter meaning | Compare actual resource costs |
| Batch-rehashing all accounts without passwords | Cannot derive new verifier from old hash | Rehash on login/reset |
| Queueing plaintext passwords to rehash later | Prolonged credential exposure | Never store passwords; rehash in verified flow |
| Rehashing before verifying | Could replace verifier with attacker input | Verify first |
| Rehashing without CAS | Overwrites concurrent password change/reset | Compare-and-swap |
| Nodes using different policies | Rehash loop | Uniform target policy |
| Auto-lowering KDF cost when CPU is high | Security downgrade | Admission, scaling, backpressure |
| Unbounded dummy KDF for every username | Enumeration mitigation becomes DoS | Admission before dummy verify |
| Unvalidated cost metadata | Record forces KDF to allocate huge resources | Bounds check before verify |
| Falling back to SHA-256 when KDF is busy | Authentication downgrade | Fail closed/throttle |
| Unbounded autoscaling on CPU | Cost spikes, still vulnerable to DoS | Max replicas + admission |
| Not draining KDF workers on scale-in | Tasks cut off or slots leaked | Graceful drain/cancellation |
| Logging hashes in metrics/logs | Offline guessing and data exposure | Metadata allowlist |

## 29. Case Study Exercises

An auth service has 8 vCPU and 4 GiB RAM per pod. The current KDF policy uses Argon2id. Peak traffic is 90 login requests/second across the cluster; some accounts still use legacy bcrypt. When a legacy login succeeds, the service rehashes to Argon2id.

A password spraying wave triples login traffic in 30 seconds. p99 latency spikes, CPU throttling occurs, and the KDF queue begins growing.

### Question 1. Why can't you just look at 8 vCPU and conclude how many logins a pod can handle?

**Hint:** You need CPU-seconds per verify, RAM per KDF, memory bandwidth, concurrency, worker pool, request mix, and latency targets.

### Question 2. Why does rehash traffic create higher load than current-hash logins?

**Hint:** A legacy login typically runs one bcrypt verify, then generates a new Argon2id hash and performs a CAS write. That is two KDF operations plus a DB write.

### Question 3. What should happen before a request enters the KDF queue?

**Hint:** Input validation, source/global/account/tenant admission, stored verifier cost bounds validation, and only then acquiring a KDF slot.

### Question 4. Does an unbounded queue help absorb bursts?

**Hint:** No. It only grows latency and memory backlogs; you need bounded queues, timeouts, and backpressure.

### Question 5. Should you automatically lower Argon2id m/t when CPU reaches 90%?

**Hint:** No. Keep the security policy, throttle traffic, cap concurrency, scale capacity within bounds, and investigate abuse.

### Question 6. Does a semaphore of 6 per pod mean a cluster-wide maximum of 6 KDFs?

**Hint:** No. With 8 pods, theoretical total concurrency can reach 48 if each pod has 6 slots.

### Question 7. Can candidate passwords be sent to a queue to rehash later when load drops?

**Hint:** No. Do not store plaintext passwords in durable queues. If not rehashed within the secure request, defer to an appropriate subsequent authentication.

### Question 8. Does a dummy KDF for non-existent accounts need rate limiting?

**Hint:** Yes. A dummy KDF still consumes CPU/RAM; admission must occur before running it.

### Question 9. If KMS/pepper is unavailable, can we verify without pepper so logins continue?

**Hint:** No. Fail closed, record a backend error code, and resolve the outage.

### Question 10. What can happen if a new node creates hashes under a different policy than an old node?

**Hint:** Rehash loops, write churn, and incompatible logins. Use verify-first/create-later with a shared target policy.

### Question 11. What could cause low CPU alongside high memory pressure?

**Hint:** Argon2id/scrypt concurrency, memory bandwidth, allocation/GC, container limits, or other workloads.

### Question 12. After a spraying wave, which metrics should be evaluated?

**Hint:** Offered/accepted/rejected rates, source/account/global limits, KDF in-flight/queue, p95/p99, CPU/RAM, throttling, backend errors, and rehash volume.

## 30. Self-Check Questions

**1. Why do password KDFs consume CPU at login?**  
Because the server must execute the same intentionally expensive computation to check the candidate password.

**2. Are CPU time and wall-clock latency the same?**  
No. CPU time measures actual CPU execution; wall time also includes scheduling, queueing, I/O, and waiting for resources.

**3. What resources can constrain Argon2id?**  
CPU, RAM, memory bandwidth, threads, and concurrency.

**4. What characterizes increasing bcrypt cost?**  
Core work typically roughly doubles when cost increases by one unit.

**5. How does PBKDF2 primarily increase cost?**  
Increasing iterations with a specific PRF.

**6. Why must signup/reset be included in capacity?**  
Those flows also generate password hashes and consume KDF resources.

**7. Why must queues be bounded?**  
Unbounded queues turn overload into backlogs, latency, and memory exhaustion.

**8. Should rate limiting sit before or after KDF?**  
Admission/rate limiting must run before KDF so blocked requests do not consume expensive verifications.

**9. What does a local semaphore limit?**  
Only that process/pod; cluster-wide total concurrency depends on the number of replicas.

**10. How many KDF operations does rehash on login typically run?**  
At least one verification of the old verifier and one new hash if an upgrade is needed.

**11. Can all old hashes be upgraded solely from the encoded hash?**  
No. You need a verified candidate password or a new password-setting flow.

**12. Can cost be automatically lowered when CPU is high?**  
No; that is a security downgrade. Use admission, capacity, backpressure, and scaling.

**13. Why does a dummy KDF also need rate limiting?**  
Because random usernames can force the server to execute CPU/RAM-expensive KDF operations.

**14. When must cost metadata be validated?**  
Before calling the KDF, to block records requesting resources beyond limits.

**15. Why measure p95/p99?**  
Because queueing and contention impact the slowest requests even while the mean remains low.

**16. Does autoscaling replace rate limiting?**  
No. Attackers can trigger unbounded scaling; max replicas and admission control are required.

**17. Why not send plaintext passwords to a background queue?**  
It creates extra storage/transit locations for the secret and extends its exposure window.

**18. Does CPU cost prevent credential stuffing with valid passwords?**  
Not by itself. MFA/passkeys, risk checks, and session controls are needed.

## Core Takeaways

**CPU cost at login is simultaneously part of security and capacity planning.** Argon2id/scrypt consume both CPU and memory; bcrypt and PBKDF2 primarily generate CPU work based on cost/iterations. Benchmark **CPU-seconds, p50/p95/p99 latency, throughput, RAM, queues, and concurrency** on production-equivalent infrastructure. Bound KDF work via **bounded worker pools, bounded queues, semaphores, backpressure, and pre-KDF rate limiting**; include total load from login, signup, reset, password change, and rehash. Never automatically lower work factors when CPU is high, never use stale verifiers to reduce load, never fall back to fast hashes, and never store plaintext passwords in queues. Maintain a uniform target policy, verify legacy hashes safely, and rehash after verification using a fresh salt and CAS. Combine **MFA, rate limits, account/session consistency, monitoring, and backup protection** so the system resists offline guessing while serving logins reliably under load.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing Argon2id, scrypt, bcrypt, PBKDF2; salts and work factors.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA, account enumeration, and login flows.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — controlling resource consumption and DoS.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — password spraying, credential stuffing, and online abuse controls.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, memory/time cost, and parallelism.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt N/r/p and memory-hard characteristics.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC, iterations, and PRF.
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify, and check_needs_rehash APIs.
- [Python asyncio — Synchronization primitives](https://docs.python.org/3/library/asyncio-sync.html) — Semaphore and concurrency bounds in async code.
- [Python concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html) — thread/process executors and worker pools.
- [Node.js Worker Threads](https://nodejs.org/api/worker_threads.html) — running CPU-intensive work off the event loop.
- [Node.js Don't Block the Event Loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop) — impact of blocking work on serviceability.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) — observing latency, throughput, and resource metrics.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — overload control, queueing, and graceful degradation.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets and authentication requirements.
