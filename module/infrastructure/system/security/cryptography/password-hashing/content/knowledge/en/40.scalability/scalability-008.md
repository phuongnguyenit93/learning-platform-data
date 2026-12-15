# Graceful Degradation: Staying Secure When the Password Hashing System Is Overloaded

A login service uses **Argon2id** to resist offline password guessing. When request volume spikes, each verification consumes substantial RAM and CPU; rising concurrent KDF tasks push pods near memory limits, lengthen queues, and drive p99 latency upward. If the system attempts to process every request, it can OOM and disrupt the database, MFA, and unrelated services. If it automatically lowers memory cost or falls back to SHA-256 to "log in faster," it weakens the password protection layer itself.

**Graceful degradation** is the ability to sustain the most critical functions when part of the system's resources or dependencies can no longer meet demand, by bounding, deferring, or rejecting lower-priority work in a controlled manner. For password hashing, the goal is **protecting verification correctness and security invariants** while recovering quickly and transparently when CPU, RAM, databases, KMS, or telemetry degrade.

The **Security Cryptography Password Hashing** module teaches storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning work factors, upgrading hashes, and protecting the login flow. The **"Graceful Degradation"** lesson belongs to the **Scalability** chapter, focusing on KDF load control and degrading functionality without turning overload into an authentication bypass.

Core principle: **when passwords cannot be verified safely, the system must reject authentication or ask clients to retry; never silently skip KDF, lower costs per request, or accept unverified passwords**. Optional work like post-login rehashing may be deferred if policy permits and the old verifier remains accepted; deferral must never involve storing plaintext passwords in queues.

## 1. What Does Graceful Degradation Mean in Authentication?

An authentication system has multiple stages:

1. Accept requests over TLS and apply input limits.
2. Enforce rate limits, account status checks, and admission control.
3. Read the verifier from the database.
4. Verify the password with Argon2id, bcrypt, scrypt, or PBKDF2.
5. Optionally rehash the verifier if the password matched and policy requires it.
6. Verify MFA, risk policy, and account state.
7. Issue a session or access token.
8. Emit audit events and telemetry.

Under heavy load, not every stage can be skipped. You can lower sampling or pause optional rehashing; **you cannot skip password verification, skip mandatory MFA, skip authorization checks, or issue sessions when required dependencies cannot verify**.

| Activity | How Can It Degrade? | Security Boundary |
| --- | --- | --- |
| Password verify | Bound concurrency, fail fast, return unavailable | Cannot log in if unverified |
| Rehash after valid verify | Deferrable if current verifier remains policy-accepted | Never queue candidates; never abandon rehash permanently |
| Signup/change/reset password | Throttle load or return retryable errors | Never store new passwords without generating secure verifiers |
| Mandatory MFA | Retry or unavailable per policy | Never drop MFA to preserve login rates |
| Database lookup | Circuit breaker, pool limits, fail closed | Never authenticate from stale caches if semantics forbid it |
| Pepper/KMS | Bounded retries, fail closed | Never omit pepper or substitute weak default keys |
| Non-essential telemetry | Reduce sampling, drop spans cleanly | Never drop mandatory audit events |
| Audit/outbox | Bounded retries and durable outbox | Never silently drop required security events |
| Auxiliary APIs | Timeouts/circuit breakers | Must never alter authentication decisions |

**Graceful degradation does not mean every request succeeds.** The goal is keeping the service stable and preserving security invariants, even when shedding part of the traffic.

## 2. Define Security Invariants Before Optimizing Load

Before designing queues, caches, or autoscaling, write down the conditions that must never be violated:

- Issue sessions only after password verification succeeds and all other mandatory factors complete.
- Use only allowlisted verifiers; KDF parameters must belong to approved profiles.
- Never automatically reduce work factors to get past high load.
- Never replace KDFs with fast SHA-256, reversible encryption, or string comparison.
- Never omit pepper when KMS is unavailable.
- Never treat database/KDF/resource errors as password mismatches.
- Never rehash before the candidate has been verified valid.
- Never store plaintext passwords in queues, caches, databases, logs, or traces.
- Never let rehash overwrite a newer password from concurrent resets/changes; use CAS/versioning.
- Never bypass MFA, account status, authorization, or session checks because the system is degraded.

These invariants distinguish **controlled performance degradation** from **security degradation**. If an approach improves availability by breaking an invariant, it is not safe graceful degradation.

## 3. Understanding Resource Consumption Across Password KDFs

Algorithms consume resources differently:

| Algorithm | Primary Cost | What to Monitor Under Heavy Load |
| --- | --- | --- |
| **Argon2id** | Memory-hard; memory cost, passes, and parallelism | RAM per KDF, peak RSS, CPU, concurrent executions |
| **scrypt** | Memory-hard; N, r, p | RAM per N/r, CPU, implementation overhead, and concurrency |
| **bcrypt** | CPU, exponential cost | CPU saturation, throttling, latency, and concurrent tasks |
| **PBKDF2** | Multi-round CPU iteration | CPU time, iteration count, throughput, and queue wait |

You cannot directly compare an Argon2id number against bcrypt cost or PBKDF2 iterations. Each profile must be benchmarked on real hardware, runtimes, and libraries.

### Estimating RAM for Argon2id

Suppose an illustrative profile has memory cost `m=65536` KiB, roughly 64 MiB per computation. With 12 concurrent verifies:

\[
12 \times 64\ \mathrm{MiB}=768\ \mathrm{MiB}.
\]

This is the parameter-defined KDF memory slice, **not total pod RSS**. Runtime, thread stacks, allocators, request buffers, DB pools, telemetry, and other tasks also need RAM.

For scrypt, ROMix memory is commonly estimated as:

\[
M_{\mathrm{scrypt}}\approx 128Nr\ \mathrm{bytes}
\]

for one execution, excluding implementation overhead and auxiliary structures. Parameter p and library implementation affect work/parallelism; measure actual peak RSS instead of treating the formula as exact total memory.

### CPU-Bound KDFs

Bcrypt and PBKDF2 exert clearer CPU pressure. If requests exceed executable workers, queue waits grow even with spare RAM. Container CPU throttling can sharply lengthen KDF durations; therefore, **CPU quotas and schedulers are part of work-factor benchmarking**.

## 4. Admission Control: Deciding Before Running KDF

Admission control determines which requests may consume expensive resources right now.

```mermaid
flowchart TD
    A[Login request] --> B[Validate size and route]
    B --> C[Rate limit by policy]
    C --> D{Allowed?}
    D -->|No| E[429 or policy response]
    D -->|Yes| F[Check KDF capacity]
    F --> G{Slot available?}
    G -->|No| H[Reject early with retry guidance]
    G -->|Yes| I[Lookup and validate verifier]
    I --> J[Run password KDF]
    J --> K{Verify result}
    K -->|Mismatch| L[Generic auth failure]
    K -->|Unavailable| M[Fail closed / service unavailable]
    K -->|Match| N[MFA and session policy]
```

Steps should proceed in order:

1. **Bound request bodies and password input bytes** before passing data to KDF.
2. Rate limit across appropriate dimensions: network source, canonicalized account key, device/risk signals, and global system.
3. Check KDF pool capacity.
4. Only when admitted, read/validate the record and execute KDF under an approved profile.
5. Distinguish mismatch, rate-limited, malformed verifier, and resource unavailable.

Placing rate limits before KDF stops bots from forcing thousands of Argon2id runs. However, do not limit solely by IP: legitimate users may share NAT/proxies, while attackers distribute sources. Combine signals and maintain policies preventing attacker-induced lockouts.

### Fail Fast or Queue?

When no slots remain, there are two choices:

- **Fail fast**: return a retryable result with no long waiting queue. Usually the easiest way to bound memory and latency.
- **Very short, finite queue**: only with clear SLOs, bounded item counts/wait times, and pre-queue admission.

Never use unbounded queues. Long queues raise latency, hold requests, and retain candidate passwords in RAM longer than necessary. **Never push passwords into message brokers or persistent job stores** for workers to hash later.

## 5. Bounded Concurrency and Resource Budgets

If a pod has a 1 GiB KDF RAM budget, do not assume 16 concurrent 64 MiB Argon2id runs are safe. Leave headroom for the runtime and other components.

Initial estimate:

\[
C_{\max}\leq
\left\lfloor
\frac{B_{\mathrm{KDF}}}{M_{\mathrm{per\ operation}}}
\right\rfloor
\]

Where:

- `B_KDF` is actual RAM budgeted for KDF after subtracting headroom.
- `M_per operation` is measured peak memory per KDF, not just the config parameter.
- `C_max` is expected maximum concurrency for that profile.

This is a **design estimate** requiring load-test validation. When supporting multiple profiles, budget by profile/cost bucket and shared total resources.

### Separate Pools or Shared Semaphore?

Options include:

- One shared semaphore for all KDFs—simple and easy to bound total concurrency.
- Separate pools for Argon2id/scrypt vs. bcrypt/PBKDF2 so one group cannot starve slots.
- Reserved capacity for interactive logins and separate limits for signup/reset/rehash.

Separate pools do not remove total CPU/RAM limits. You still need a **global budget** or inter-pool coordination. A pod running 8 Argon2id and 8 scrypt jobs simultaneously can still blow RAM even if each individual pool stays "within limit."

### Do Not Confuse Argon2id Parallelism With Request Concurrency

Argon2id's p parameter sets lanes within a single computation. It is not the number of concurrent logins the service may accept. Both concepts must be benchmarked and bounded separately.

## 6. Prioritizing Work: Preserve the Verification Path, Defer Optional Tasks

Not all KDF-generating tasks carry equal priority:

| Task | Suggested Operational Priority | Under Overload |
| --- | --- | --- |
| Password verification for login | High, rate-limited | Admit cleanly; reject retryably if out of capacity |
| Password verification before sensitive actions | High per policy | Never skip verify; may require retry/step-up |
| Generating verifier for new password | Required to complete change | Throttle or reject temporarily; never store plaintext |
| Rehash after valid login | Optional if legacy remains accepted | Skip in this turn, emit metric, retry on next login |
| Passwordless batch migration | Cannot build valid verifier for same password | Never run jobs assuming offline rehashing |
| Detailed telemetry spans | Lower than verification | Reduce sampling/attributes; never block logins |
| Mandatory audit events | Security/compliance | Use durable outbox; never silently drop |

**Rehash-on-login can be optional after password verification**, provided the existing verifier still satisfies policy. If the legacy algorithm is banned or credential compromise is evidenced, never skip upgrading and issue a session normally; enforce forced reset or recovery per policy.

Never defer rehashing by writing candidate passwords to a queue. To retry on a future login, track only non-sensitive migration state like scheme/policy version, never the password.

## 7. Never Lower Work Factors to Ride Out Overload

An anti-pattern:

```text
if server_is_busy:
    use_sha256(password)
else:
    use_argon2id(password)
```

This creates two load-dependent security tiers that attackers can trigger deliberately. Weak verifiers written during overload become far easier targets for offline guessing later.

Never:

- Automatically reduce memory cost/iterations based on queued requests.
- Fall back from Argon2id/bcrypt/scrypt/PBKDF2 to SHA-256 or MD5.
- Use fast hashing when KMS/pepper is unavailable.
- Drop salts or use a shared salt to save cost.
- Skip verification and merely check account existence.
- Accept passwords from cached outcomes without explicit policy.

Work factor changes must happen as **approved policy upgrades/rollbacks**, benchmarked, versioned, and controlled across readers/writers. Never tune costs per request or for transient load conditions.

## 8. HTTP Status Codes and Responses When Degraded

Response codes should reflect the exact API-layer limit while preventing account enumeration:

| Situation | Appropriate Response | Notes |
| --- | --- | --- |
| Request exceeds caller rate limit | `429 Too Many Requests` | May include Retry-After; avoid leaking account |
| Server KDF pool exhausted | `503 Service Unavailable` | Not a wrong password; retry with jitter |
| Database or KMS unavailable | `503 Service Unavailable` | Fail closed; never drop security dependencies |
| Password verify completed and mismatched | Generic auth failure per contract | Never leak verifier/scheme |
| Verifier malformed/unsupported | Internal error/unavailable per policy | Never convert into successful login |
| Mandatory MFA fails due to MFA outage | Unavailable or safe retry flow | Never skip MFA |
| Session store cannot write | Unavailable | Never return success without safely issued session |

429 usually indicates caller/policy limits; 503 usually indicates server or dependency unavailability. Public responses must stay consistent so account existence is never revealed. Never return a distinct message saying an account is locked from too many bad tries if that enables identity probing.

### Retry-After and Retry Storms

When returning retryable responses:

- Use bounded wait intervals suited to SLOs.
- Encourage exponential backoff and jitter on clients.
- Prevent browsers/mobile apps from immediately firing multiple retries.
- Cap total retries and never retry password mismatches.
- Never run infinite automatic KDF retries inside the server.

An overloaded system can suffer a **retry storm**: every failed request spawns multiple new ones, shrinking effective capacity further. Retry policies are part of admission control.

## 9. Circuit Breakers and Timeouts for Dependencies

Circuit breakers protect the auth service when the DB, KMS, or session store fails repeatedly. However, distinguish which dependencies may degrade:

| Dependency | Can Be Bypassed on Failure? | Handling |
| --- | --- | --- |
| Credential database | No | Fail closed; never verify from untrusted records |
| Pepper KMS/HSM when credential requires pepper | No | Fail closed; never try a pepperless path |
| MFA provider when MFA is mandatory | No | Retry/unavailable/verified recovery |
| Session store | No if required to create/check session there | Never report login success without existing session state |
| Telemetry collector | May drop/reduce optional telemetry | Bounded queue, timeouts, separate auditing |
| Feature/config service | Depends on approved cache policy | Use only verified, versioned configs with safe fallbacks |
| Email notifications | May retry via outbox post-commit | Do not roll back password changes on transient email errors if policy allows; require audit/outbox |

Timeouts must fit within the overall request budget and align with KDF execution times. **Never set a timeout so low that awaiting cancels while the native KDF keeps running with its semaphore already released**; that allows physical tasks to exceed limits.

## 10. Python: KDF Admission Control With a Finite Semaphore

The example below illustrates bounding concurrent Argon2id verifies inside one process. It uses a fixed-worker thread pool and semaphore so **tasks are never submitted unboundedly to the executor**.

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class KDFCapacityUnavailable(Exception):
    pass


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


KDF_CONCURRENCY = 4  # Example; must be benchmarked against real RAM/CPU.
KDF_SLOTS = asyncio.Semaphore(KDF_CONCURRENCY)
KDF_EXECUTOR = ThreadPoolExecutor(max_workers=KDF_CONCURRENCY)

hasher = PasswordHasher(
    memory_cost=65536,  # KiB: illustrative profile
    time_cost=3,
    parallelism=1,
)


def verify_sync(stored_verifier: str, candidate: str) -> bool:
    try:
        return hasher.verify(stored_verifier, candidate)
    except VerifyMismatchError:
        return False


async def verify_with_admission(
    stored_verifier: str,
    candidate: str,
) -> VerifyStatus:
    # Body byte cap, rate limits, verifier parser/cost allowlist
    # must execute before this function at the service layer.
    if KDF_SLOTS.locked():
        raise KDFCapacityUnavailable()

    await KDF_SLOTS.acquire()
    loop = asyncio.get_running_loop()
    future = None
    try:
        future = loop.run_in_executor(
            KDF_EXECUTOR,
            verify_sync,
            stored_verifier,
            candidate,
        )
        # shield keeps the native worker running if the HTTP task
        # is cancelled; the slot is released only when KDF truly finishes.
        matched = await asyncio.shield(future)
        return VerifyStatus.MATCH if matched else VerifyStatus.MISMATCH
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return VerifyStatus.UNAVAILABLE
    finally:
        if future is None or future.done():
            KDF_SLOTS.release()
        else:
            # Cancelled request does not mean the KDF thread stopped.
            # Callback releases slot once underlying future completes.
            future.add_done_callback(lambda _: KDF_SLOTS.release())
```

### Limitations of the Example

- The semaphore bounds only **one process**. Across 10 pods, total concurrency can reach 10× slots; calculate global capacity.
- The example omits rate limiters, verifier parsing, PHC cost allowlists, body-size caps, metrics, and MFA.
- Never submit unboundedly to a thread pool; the semaphore must cover the full duration the worker actually runs.
- Request cancellation does not necessarily stop native KDFs. Hold slots until the future finishes to avoid overcommitting.
- Never log candidates or stored verifiers.
- When KDF slots run out, return a capacity error; never switch algorithms/costs to keep going.

In production, inspect cancellation behavior for your specific runtime, executor, and library; add shutdown/drain policies, bounded ingress concurrency, and per-profile semaphores if multiple KDF types coexist.

## 11. Separating Budgets for Verify, New Hash, and Rehash

A successful login may require two KDF operations:

1. Verify the password against the stored verifier.
2. Compute a new verifier if policy requires rehashing.

If both share one pool under high load, rehashing can raise response times. One strategy:

- **Prioritize capacity for mandatory verification**.
- Run rehash only if capacity remains and policy permits.
- If skipped this turn, retain the old verifier provided it remains within the allowlist and support window.
- Emit aggregate metrics to track migration backlogs.
- Never store candidate passwords to rehash later.

Signup, password change, and reset require new hashes to complete. Without capacity, never store unhashed passwords; return a retryable error and let clients resubmit over protected channels.

### Conditions for Temporarily Skipping Rehash

Deferral is permissible only when:

- Password verified cleanly against the current verifier.
- Current scheme/cost remains allowed by policy.
- No active incident mandates immediate password change or disabling legacy algorithms.
- Backlog metrics and remediation timelines are tracked.
- Skipping does not bypass MFA, account state, or session policies.

If a weak verifier is banned or a password is confirmed compromised, never allow login to proceed merely because the rehash pool is full. Enforce forced reset/recovery per policy.

## 12. Protecting Signup, Password Change, and Reset Under Overload

Flows creating new passwords must execute password KDFs. Capacity can be partitioned, yet fast hashes must never serve as fallbacks.

| Flow | When Out of Capacity | Never Do |
| --- | --- | --- |
| Signup | Reject temporarily or retry with jitter | Create accounts with plaintext passwords or fast hashes |
| Password change | Keep old credential; report incomplete and allow retry | Report success before new verifier is saved |
| Password reset | Keep token valid within policy bounds or require restart; return clear status | Consume token and abandon without recovery |
| Rehash-on-login | Skip temporarily if legacy remains allowed | Queue candidate in broker or downgrade |
| API key issuance | Use appropriate CSPRNG/DB workflows; separate limits | Use password KDFs as a substitute for entropy |

Reset flows must handle single-use tokens carefully: if a token is consumed before KDF and the verifier-update transaction complete, users lose reset capability. Order transactions/consumption so tokens are marked consumed only upon successful update; use TTL-bounded reservations if KDF executes outside the transaction.

## 13. Do Not Let Telemetry Overload the Auth Service

During traffic spikes, spans, logs, and exceptions surge too. Synchronous exporters or unbounded queues in observability pipelines can add latency and memory pressure to the auth service.

Acceptable degradations:

- Lower sampling rates on routine successful traces.
- Cap spans and attributes per trace.
- Drop debug logs or sample non-essential logs.
- Use finite exporter queues and timeouts.
- Strip unnecessary baggage/attributes.

Never:

- Disable mandatory audit events without a replacement plan.
- Log passwords/verifiers to "avoid needing tracing."
- Block logins indefinitely waiting for a collector.
- Send production telemetry to unapproved backends.

Separate **trace sampling** from **audit durability**. Critical audits can write to a transactional outbox inside the credential transaction for worker forwarding later. If the outbox fills or a mandatory audit store is unavailable, sensitive actions may need to fail per policy.

## 14. Multi-Layered Rate Limiting

Rate limiting reduces requests reaching KDFs while avoiding denial of service for legitimate users.

| Layer | Key/Dimension | Purpose |
| --- | --- | --- |
| Edge/gateway | IP/network, route, global request rate | Block large bursts before hitting the app |
| Account | Canonicalized account key, risk state | Curb guessing focused on one account |
| Device/session risk | Evaluated device signals | Add context; never use as absolute identity |
| KDF pool | Active verify/hash operations | Directly protect RAM/CPU |
| Global service | Total KDF concurrency/throughput | Protect cluster when many pods are loaded |
| Recovery | Reset/email/SMS requests per account/source | Curb spam and account enumeration |

**Never lock accounts solely after a fixed count of wrong tries** if attackers can deliberately lock victims' accounts. Combine delays/rate limits, risk signals, MFA, and appropriate notifications. Never count KDF unavailability as a wrong password attempt.

### Account Keys Must Be Protected

If using emails/usernames as rate-limit keys, canonicalization must match account lookups; never log raw keys containing PII. Internal keyed hashes can be used for metrics/correlation when needed, provided the HMAC key is managed separately and such data does not replace auditing.

## 15. Autoscaling: Helpful, Not a Substitute for Admission Control

Autoscaling can add pods when CPU/RAM/queues rise, yet password KDFs introduce specific quirks:

- New pods take time to boot and load libraries/native runtimes.
- More pods also raise total concurrent KDFs, potentially overloading database/KMS/session store.
- If nodes lack RAM, the scheduler may trigger node-wide memory pressure.
- CPU-based scale-out can arrive too late after Argon2id has already driven up memory pressure.
- Scaling in while KDFs are executing can interrupt requests or trigger retries.

Therefore:

1. Enforce **local admission control** even with autoscaling enabled.
2. Set resource requests/limits reflecting peak KDFs plus overhead.
3. Scale on multiple signals: CPU, RSS/memory pressure, active KDFs, queue wait, request latency.
4. Implement startup/readiness probes and graceful shutdown to drain running tasks.
5. Cap cluster-wide concurrency, not just per-pod.
6. Check downstream capacity before raising pod counts.

Autoscaling cannot make an unreasonable KDF config safe. Benchmarks and resource budgets remain foundational.

## 16. Multi-Region and Failover Capacity

If one region fails, traffic may shift to a surviving region. If the target region already runs near capacity, full failover can take it down too.

Failover plans must establish:

- Available KDF capacity in the target region under failover load.
- Whether database replicas/primaries provide adequate consistency for credentials and credential versions.
- Whether KMS/HSM keys/peppers are accessible from the target region.
- Whether session stores and revocation state meet consistency requirements.
- Which Argon2id/scrypt/bcrypt/PBKDF2 profiles are supported in that region.
- Whether rate limits and global concurrency coordinate across regions.

**Never lower costs in a failover region just to accept more logins.** If capacity falls short, shed traffic per policy, prioritize critical functions, and return unavailable for load that cannot be served safely.

With strictly local regional rate limits, attackers can spread requests across regions to exceed aggregate quotas. Enforce global limits or cross-region risk controls when required by your threat model.

## 17. Graceful Shutdown, Cancellation, and Request Timeouts

An HTTP request can be cancelled by the client while a native KDF continues running. If the server immediately frees the semaphore when the coroutine cancels, it can admit a new KDF while the old one still consumes RAM/CPU.

Principles:

- Track the **actual execution time of KDF workers**, not just HTTP request lifetime.
- Never release slots until the native task truly finishes.
- On shutdown, stop admitting new KDFs and drain tasks within a bounded time.
- Never kill workers in ways that corrupt memory accounting.
- Past the shutdown deadline, record interrupted tasks and let clients retry per policy; issue no sessions.
- Keep queues finite and never persist passwords to durable queues.

Not all native libraries support safe cancellation. Verify actual behavior of your runtime and bindings.

## 18. Metrics and Alerts for Graceful Degradation

To pinpoint where the system is degrading, separate metrics clearly:

| Metric | Meaning |
| --- | --- |
| `kdf_active_operations` | KDFs currently executing |
| `kdf_admission_rejected_total` | Requests rejected for lack of slots |
| `kdf_queue_wait_seconds` | Wait time if using a finite queue |
| `kdf_verify_duration_seconds` | Verify latency by scheme/profile bucket |
| `kdf_hash_duration_seconds` | New hash generation latency |
| `kdf_memory_peak_bytes` | Measured/estimated peak memory per worker or pod |
| `kdf_worker_utilization` | Worker pool utilization |
| `auth_rate_limited_total` | Rate-limited requests |
| `auth_unavailable_total` | Verifies unable to complete due to dependency/resource |
| `password_rehash_skipped_total` | Deferred optional rehashes |
| `password_rehash_cas_conflict_total` | CAS conflicts updating verifiers |
| `auth_login_p95_p99_seconds` | End-to-end user experience |
| `db_pool_wait_seconds` | Time waiting for DB connections |
| `kms_request_errors_total` | Pepper/key retrieval errors |
| `telemetry_export_dropped_total` | Dropped non-essential spans/logs |

Never use high-cardinality labels like account ID, email, password, verifier, trace ID, or token. Emit approved schemes, policy versions, regions, outcome enums, and buckets.

### Alerts Should Pair With Actions

- Active KDFs continuously hitting cap → check load shedding and capacity.
- Rising p99 alongside rising RSS → inspect Argon2id/scrypt concurrency.
- Rising CPU throttling → inspect bcrypt/PBKDF2 workers and quotas.
- Rising skipped rehashes → monitor backlog and legacy retirement deadlines.
- Unavailable rising while mismatches stay flat → investigate resources/KMS/DB rather than locking accounts.
- Rising telemetry drops → trim instrumentation or scale collectors; never arbitrarily raise or lower KDF costs.

## 19. Runbook When Password KDFs Overload

### Phase 1: Confirm and Scope

1. Confirm login latency, 429/503s, active KDFs, queue wait, RSS, and CPU throttling.
2. Distinguish legitimate bursts, credential stuffing, bots, retry storms, and dependency outages.
3. Identify the pressured scheme/profile: Argon2id/scrypt memory vs. bcrypt/PBKDF2 CPU.
4. Check DB pools, KMS, MFA, and session stores to avoid misidentifying the bottleneck.
5. Check for recent releases, parameter changes, or rehash rollouts.

### Phase 2: Protect Capacity

1. Enable/tighten admission control and bounded concurrency.
2. Enforce edge/account/global rate-limit policies.
3. Fail fast when slots are exhausted; use 429 for caller quotas and 503 for capacity/dependencies.
4. Lower trace sampling/debug logs and non-essential tasks.
5. Temporarily pause optional rehashes if legacy verifiers remain accepted.
6. Temporarily throttle signups or password changes/resets via retryable errors without storing plaintext.
7. Maintain mandatory MFA, password verification, peppering, and authorization.

### Phase 3: Recover and Verify

1. Scale or route to appropriately sized workers if downstream dependencies have headroom.
2. Watch active KDFs, queues, p95/p99, and unavailable rates.
3. Verify request cancellation is not freeing slots prematurely.
4. Confirm rejected password changes/resets left no partial state.
5. Verify no sessions were issued when password verify/MFA/session store did not complete.
6. Once load stabilizes, re-enable rehashes via canary and quotas.
7. Assess remaining legacy verifiers by account and upgrade plans.

### Phase 4: Postmortem

- Identify root cause: bad benchmarks, excessive concurrency, retry storms, bots, cost rollout, or insufficient capacity.
- Update capacity models and alert thresholds.
- Audit logs/traces to confirm zero passwords, verifiers, peppers, or tokens leaked.
- Record rejected requests, degraded duration, and user impact.
- Never declare the incident resolved while verifiers remain unverifiable or security dependencies fail open.

## 20. Failure Behavior Matrix by Component

| Failed Component | Safe Behavior | Forbidden Behavior |
| --- | --- | --- |
| KDF pool full | Controlled reject/retry; bounded wait if policy permits | Spawning unbounded KDFs or using fast hashes |
| Argon2id memory allocation error | Unavailable; measure and restore capacity | Skipping verify or lowering m/t/p automatically |
| bcrypt/PBKDF2 CPU saturation | Cap workers/throughput, shed traffic | Accepting passwords without verifying |
| Credential DB error | Fail closed, circuit breaker | Using untrusted verifiers or stale caches outside policy |
| Pepper KMS error | Unavailable, preserve key requirement | Verifying without pepper |
| MFA provider error | Appropriate retry/recovery | Bypassing mandatory MFA |
| Session store error | Do not issue session, bounded retries | Returning login success with no session state |
| Telemetry collector error | Drop non-critical spans, bounded exporter | Blocking KDFs indefinitely for collector |
| Audit store error | Durable outbox or reject sensitive action per policy | Silently dropping mandatory audits |
| Email/SMS error after reset | Outbox retry; clear credential state | Sending plaintext passwords or tokens to logs |
| Autoscaler failure | Service-level admission control, shed traffic | Relying on scaling to self-heal |
| Region failover | Capacity-aware routing and quotas | Dumping full traffic past target region's capacity |

## 21. Self-Assessment Scenarios

### Scenario A — Argon2id Causes Pod OOM

A pod runs a 64 MiB Argon2id profile and receives 30 concurrent requests. RSS exceeds memory limit and the container is OOM-killed.

**Question:** Should we lower memory cost to 8 MiB directly inside the handler?

**Suggested Answer:** No. Bound concurrency/admission to the RAM budget, fail fast when slots run out, inspect retry storms, and benchmark capacity. Changing work factors is an approved policy change, not a per-request adjustment.

### Scenario B — PBKDF2 CPU Saturation

A system uses PBKDF2 with a high iteration count. CPU throttling rises and request queues lengthen while RAM remains available.

**Question:** Will simply adding RAM fix it?

**Suggested Answer:** No. Bound workers/concurrency, measure CPU time, quotas, and throughput; scale CPU cleanly or shed traffic. Never lower iterations arbitrarily.

### Scenario C — Rehash Doubles Login Latency

Password verification succeeds, yet the app immediately runs a new Argon2id hash for every old account. During spikes, login p99 surges.

**Question:** Can we defer rehashing?

**Suggested Answer:** Yes, provided the old verifier remains policy-accepted and no incident mandates immediate upgrade. Emit backlog metrics and rehash only when capacity exists; never push candidate passwords into queues.

### Scenario D — KMS Unavailable

The required pepper cannot be fetched from KMS. A team temporarily drops the pepper so logins continue.

**Question:** Why is this not graceful degradation?

**Suggested Answer:** It alters security semantics and creates a weaker verification path. Fail closed, restore KMS, or use verified recovery.

### Scenario E — Cancelled Requests

Clients time out after 100 ms while native Argon2id threads run 300 ms. The server frees the semaphore immediately upon HTTP task cancellation and admits more requests.

**Question:** What is the consequence and fix?

**Suggested Answer:** Actual KDF executions exceed the concurrency cap. Hold slots until the worker/native future actually finishes; verify cancellation semantics and drain on shutdown.

### Scenario F — Retry Storm After 503

Mobile clients automatically retry login 5 times immediately upon receiving 503. Many clients amplify load further.

**Question:** What adjustments are needed?

**Suggested Answer:** Appropriate Retry-After, exponential backoff with jitter, retry caps; server fails fast and avoids infinite internal KDF retries.

### Scenario G — Slow Audit Collector

The trace exporter slows down, stalling auth service responses. A team wants to turn off all logging and auditing.

**Question:** Which parts can degrade?

**Suggested Answer:** Reduce sampling/drop non-essential telemetry and use bounded exporters. Mandatory audits need a durable path like a transactional outbox or rejecting sensitive actions per policy; never silently drop audits.

### Scenario H — Region Failover

Region A loses power, shifting all logins to Region B, which only has capacity for 40% of normal load.

**Question:** Should Region B lower Argon2id cost to serve 100%?

**Suggested Answer:** No. Use admission control, global quotas, capacity-aware routing, and retry messages; preserve verifier, pepper, MFA, and session invariants. Never weaken password KDFs to mask missing capacity.

## 22. Graceful Degradation Checklist for Password Hashing

1. **State security invariants clearly:** never issue sessions without verifying; never skip MFA/pepper/authorization.
2. **Benchmark each KDF:** Argon2id/scrypt memory, bcrypt/PBKDF2 CPU, p95/p99, and peak RSS.
3. **Size concurrency:** base on real budgets and headroom, not just KDF parameters.
4. **Pre-KDF admission control:** input bounds, rate limits, and slot checks.
5. **Concurrency caps:** finite semaphores/pools per pod and global capacity.
6. **Finite queues:** short, with deadlines; prefer failing fast when out of slots.
7. **Never store plaintext:** never queue passwords, never log/trace/cache candidates.
8. **No downgrades:** no SHA-256 fallbacks, no lowering work factors under load.
9. **Separate priorities:** mandatory verify first; optional rehash deferrable if policy allows.
10. **Handle banned legacy safely:** if a scheme is banned/compromised, enforce forced reset/recovery.
11. **Accurate error codes:** distinguish mismatch from 429, 503, KMS unavailable, and malformed verifiers.
12. **Controlled retries:** Retry-After, exponential backoff, jitter, and total retry caps.
13. **Circuit breakers:** apply to DB/KMS/session store with fail-closed semantics.
14. **Safe timeouts/cancellations:** never free slots before native KDF terminates.
15. **Bounded telemetry:** cut sampling/debug spans; keep mandatory audit events.
16. **Bounded autoscaling:** evaluate CPU, RAM, queues, active KDFs, and downstream capacity.
17. **Failover capacity:** verify global quotas, regions, KMS, DB, and session consistency.
18. **CAS and transactions:** prevent rehashes from overwriting concurrent password changes/resets.
19. **Monitoring:** active KDFs, rejections, queue wait, RSS, p99, unavailable, skipped rehashes, and KMS errors.
20. **Runbooks:** triggers, owners, write-only kill switches, recovery, and postmortems.

**Graceful degradation for password hashing means preserving verification quality within controllable resource bounds.** When KDFs overload, systems should cap concurrency, rate limit, fail fast, and defer optional tasks like rehashing if old verifiers remain accepted. They must continue requiring password verification, MFA, peppers, and session policies; never queue passwords, never auto-lower costs, and never substitute fast hashes. By combining capacity models for Argon2id/scrypt/bcrypt/PBKDF2, admission control, proper timeout/cancellation handling, bounded telemetry, and clear runbooks, services can degrade gracefully without turning an availability incident into an authentication vulnerability.
