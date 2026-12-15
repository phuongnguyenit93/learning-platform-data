# Queueing and Concurrency

A login service uses Argon2id with `memory_cost=65536 KiB` (64 MiB). Under normal traffic, one instance processes 8 password verifications concurrently. During peak hours, the autoscaler scales up to 12 instances; each instance still allows 8 concurrent KDF operations. Estimated algorithmic memory alone can reach **12 × 8 × 64 MiB = 6 GiB**, excluding heap, database connections, web workers, caches, thread stacks, and the operating system. A credential stuffing wave can exhaust RAM, OOM-kill workers, and prevent legitimate users from logging in.

Password hashing is designed to be intentionally resource-intensive. Therefore, as a system scales, the question is not just "how many requests per second?" but also **how many KDF operations are running, how many are waiting, how much RAM/CPU each consumes, whether cancelled requests keep running, and how multiple nodes share a budget**.

**Queueing and concurrency** are how you regulate password verifier verification/creation work so the service stays within resource limits under both normal load and attacks. For the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, this lesson connects knowledge of Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, and login flows with **admission control, bounded worker pools, bounded queues, backpressure, fairness, autoscaling, and operational observability**.

The lesson **"Queueing and Concurrency"** belongs to the **Scalability** chapter. Its focus is calculating capacity from KDF RAM/CPU, structuring bounded worker pools and queues, coordinating multiple nodes, handling cancellations, and ensuring queued jobs never grant access using stale credentials.

The goal is building an authentication flow that withstands load while preserving password hashing quality. **Never increase concurrency unboundedly just to lower latency, and never arbitrarily lower the work factor to cure overload.**

## 1. Why Do Password KDFs Need a Dedicated Queue?

A login request typically performs several different tasks:

```text
HTTP request
  -> parse/validate body
  -> rate limit / abuse checks
  -> resolve account + read credential metadata
  -> validate verifier format and cost
  -> password KDF verify
  -> account state / MFA / forced-change checks
  -> issue session or reject
```

Among these, the KDF step is designed to consume CPU and/or RAM. If executed directly on every web worker without limits, a request burst can cause:

- **Memory exhaustion:** many Argon2id/scrypt operations allocating large memory regions together.
- **CPU saturation:** bcrypt/PBKDF2 and other KDFs hogging CPU and slowing other requests.
- **Thread starvation:** worker threads held long by KDFs, stalling DB/network callbacks.
- **Queue growth:** requests arriving faster than processing rate, causing unbounded backlog and wait-time growth.
- **Cascading failure:** timeouts causing client retries, creating more requests/KDFs in a feedback loop.
- **Unequal service:** one tenant, IP, or account group consuming all slots needed by others.
- **Autoscaling oscillation:** adding pods raises total KDF concurrency beyond cluster RAM/CPU or DB capacity.

**A KDF queue does not replace rate limiting.** Rate limiting decides which requests are allowed to try; KDF admission decides which requests that passed checks may occupy a compute slot. Both are needed.

## 2. Distinguishing Concurrency, Queue Depth, Throughput, and Latency

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency / in-flight KDF** | Number of KDF operations currently running | 8 concurrent Argon2id operations |
| **Queue depth** | Number of operations admitted but not yet started | 4 requests waiting for a slot |
| **Worker count** | Number of workers executing KDFs in parallel | Thread pool of 8 workers |
| **Throughput** | Number of operations completed per unit time | 30 verifies/second |
| **Service time** | Execution time of the KDF itself | 120 ms |
| **Queue wait time** | Time a request waits before executing | 50 ms |
| **End-to-end latency** | Total time from receiving request to response | 210 ms |
| **Admission rejection** | Requests rejected due to exhausted budget | KDF pool full |

A system can have stable concurrency while latency climbs due to queue wait. Conversely, a queue depth of 0 does not guarantee safety: if concurrency is too high, RAM may already be over-allocated before a queue ever forms.

**Do not monitor only CPU or requests/second.** For password KDFs, simultaneously track `kdf_inflight`, `kdf_queue_depth`, `kdf_wait_ms`, `kdf_duration_ms`, peak RAM, and rejected requests.

## 3. KDF Cost Determines Concurrency Limits

### Argon2id

Argon2id has three primary parameters:

| Parameter | Meaning |
| --- | --- |
| `m` / `memory_cost` | Required memory, in KiB in many APIs |
| `t` / `time_cost` | Number of passes / time cost |
| `p` / `parallelism` | Number of lanes/parallelism in the algorithm |

With `memory_cost = 65536 KiB`:

```text
1 verify:  algorithmic memory roughly 64 MiB
4 verifies:                           256 MiB
8 verifies:                           512 MiB
16 verifies:                          1024 MiB = 1 GiB
32 verifies:                          2048 MiB = 2 GiB
```

This is an **estimate of the KDF memory portion**, not exact process/container RSS. `parallelism` does not mean multiplying `memory_cost` by `p`; Argon2 divides the memory across lanes. However, `p`, the backend, and the implementation affect CPU, scheduling, and overhead. Benchmark the real library on target infrastructure.

### Scrypt

Scrypt typically uses `N`, `r`, `p`. A baseline estimate for the core memory portion is:

\[
\mathrm{memory}\ \approx 128 \times N \times r\ \text{bytes}
\]

For example, `N=2^15`, `r=8` yields roughly 32 MiB of core memory. This is not actual RSS, and `p`/implementation can change CPU, buffers, and peak memory. **Never compare this scrypt figure directly against Argon2id `m` without benchmarking.**

### Bcrypt and PBKDF2

- **Bcrypt** scales cost primarily via cost/rounds; CPU time is the key capacity factor.
- **PBKDF2** scales cost primarily via iteration count and PRF; CPU time is the key capacity factor.
- These two algorithms lack a memory-hard parameter equivalent to Argon2id's `memory_cost`.

### Verification Load vs. Hashing Load

A successful login may run **verify old hash then create new hash** if lazy rehash is needed. Registration, resets, and password changes also create new verifiers. Thus the KDF pool must account for:

1. Successful password verifications.
2. Failed password verifications.
3. Dummy verifications for non-existent accounts (if used by design).
4. Hashing on registration/reset/password change.
5. Lazy rehashing after a valid verification.
6. Migration/administrative credential workflows.

**Do not count only successful logins.** Wrong-password requests still consume a KDF operation; an attacker does not need to know a password to exhaust resources.

## 4. Calculate RAM Budgets Before Setting Concurrency

A simple planning formula:

\[
C_{\max} \leq
\left\lfloor
\frac{R_{\text{limit}}-R_{\text{baseline}}-R_{\text{reserve}}}
{R_{\text{KDF-per-job}}}
\right\rfloor
\]

Where:

- `R_limit`: container/VM memory limit.
- `R_baseline`: peak memory of the app, runtime, DB pool, cache client, telemetry.
- `R_reserve`: headroom for bursts, GC, deploys, kernel, and other workloads.
- `R_KDF-per-job`: measured peak memory of one KDF under the running configuration.

Illustrative example:

```text
Container memory limit             2048 MiB
Application + runtime baseline      512 MiB
Operational reserve                 512 MiB
Measured KDF peak per invocation     80 MiB

Remaining KDF budget:
    2048 - 512 - 512 = 1024 MiB

RAM-derived concurrency ceiling:
    floor(1024 / 80) = 12
```

The figure 12 is only a **RAM-derived ceiling** in the example. CPU, thread count, p99 latency, downstream capacity, pod count, and burst patterns may force actual concurrency much lower. Never put the theoretical ceiling straight into production configuration.

### Headroom and Simultaneous Peaks

Do not size from average RSS. An Argon2id operation can allocate nearly its entire memory region for a window; if 8 operations start nearly together, peak memory approaches their sum. Measure:

- RSS/container memory with no KDFs running.
- Peak RSS with 1, 2, 4, 8... concurrent operations.
- Memory pressure and OOM kills under load testing.
- Impact of rehash (verify + new hash) and dummy verifies.
- GC/runtime latency and memory allocator behavior.
- Peaks when rolling deployments/autoscaling start multiple new processes.

**Never set concurrency as `RAM_limit / memory_cost`** because that ignores baseline, overhead, and reserve.

## 5. CPU Budget and Service Time

Memory-hardness does not make CPU free. Argon2id and scrypt still consume CPU; bcrypt/PBKDF2 depend heavily on compute work factors.

Measure under the intended production configuration:

| Metric | Objective |
| --- | --- |
| Verify duration p50/p95/p99 | Actual KDF latency by algorithm/cost |
| Hash duration p50/p95/p99 | Verifier creation cost, especially reset/rehash |
| CPU utilization / throttling | Identify container CPU limits |
| KDF throughput | Operations completed/second |
| Run queue / worker occupancy | Whether workers are saturated |
| Request latency | Impact on login and other APIs |
| Memory peak | Stays within limit at concurrency ceiling |

If a single verify takes 100 ms CPU-equivalent on one core, one core ideally handles ~10 operations/second. Real numbers also depend on parallelism, scheduling, CPU quotas, contention, and memory bandwidth. **Never use this simple division in place of benchmarking.**

## 6. Bounded Queues: Why Unbounded Queues Are Dangerous

An unbounded queue may appear to avoid rejecting logins during spikes. In reality, it converts overload into:

- Ever-growing wait times.
- Requests holding candidate passwords and related objects in memory longer.
- Client timeouts triggering retries, creating new backlogs.
- Stale requests (password changed, reset flow expired) still getting executed.
- Queue and executor memory growing beyond KDF working memory.
- A tenant/bot taking queue spots ahead of legitimate users.

**Queues must have bounded depth and bounded wait time.** When full, the service must apply backpressure or fail fast with an appropriate response instead of accepting every request and letting them time out minutes later.

### Worker Pool Model

```mermaid
flowchart TD
    A[HTTP login request] --> B[Validate input + rate limit]
    B --> C[Read verifier + preflight cost]
    C --> D{Admission slot available?}
    D -->|No| E[Reject / bounded backpressure]
    D -->|Yes| F[Bounded KDF queue]
    F --> G1[Worker 1]
    F --> G2[Worker 2]
    F --> G3[Worker N]
    G1 --> H[Verify result]
    G2 --> H
    G3 --> H
    H --> I[Recheck credential version / MFA / account state]
    I --> J[Issue session or reject]
```

The worker pool bounds running KDF operations. The queue bounds admitted-but-not-running operations. Both must be managed against the **total process/pod budget**, not just HTTP worker counts.

### Queue Policies to Decide

- **Max queue length:** maximum waiting jobs allowed.
- **Max wait:** maximum time a request waits before rejection.
- **Admission mode:** reject immediately, wait briefly for a slot, or enqueue bounded.
- **Priority:** ordering among login, reset, registration, rehash, and dummy verification.
- **Fairness:** preventing one tenant/IP from occupying all slots.
- **Cancellation:** whether client disconnect cancels the actual KDF or only stops waiting for its result.
- **Expiry:** whether the job is still valid when its turn arrives.
- **Failure mode:** whether pool/queue/limiter unavailability fails closed or degrades per policy.

## 7. Pre-KDF Admission Control

Admission control decides whether a request may consume KDF budget. It must execute **before invoking KDF**, after cheap but essential checks:

1. Bound HTTP body size and password bytes.
2. Validate identifier format and resolve tenant/account safely.
3. Apply rate limits and abuse checks.
4. Read verifier from an authoritative source.
5. Preflight algorithm, PHC format, `m,t,p`, or legacy cost.
6. Check KDF worker budget.
7. Execute verify inside the bounded pool.

**Never allocate based on arbitrary KDF parameters from a request.** Costs must be read from a valid stored verifier and checked against an allowlist/bounds before calling the library. A verifier with `m=999999999` must be blocked before KDF; never lower `m` to attempt verification.

### Distinguishing Rate Limits and KDF Semaphores

| Mechanism | Limits | Example |
| --- | --- | --- |
| Per-IP / prefix rate limit | Frequency from source | Max attempts per window |
| Per-account/identifier throttle | Targeting of a single account | Curbs repeated attempts against one account |
| Tenant quota | One tenant monopolizing the system | Per-tenant budget |
| Global request admission | Total auth service load | Max N login requests in processing |
| KDF semaphore | In-flight KDF operations | Max 8 Argon2id operations/pod |
| Bounded queue | Waiting jobs | Max 4 jobs/pod |

One NAT IP may represent many legitimate users; one attacker may distribute across IPs. Never rely on a single limiter. Combine signals and keep public responses uniform enough to avoid account enumeration.

## 8. Never Put Plaintext Passwords Into Durable Queues

This is a critical design rule:

**Never push plaintext passwords, normalized passwords, Base64-encoded passwords, temporarily encrypted passwords, or request bodies containing passwords into Redis, Kafka, RabbitMQ, SQS, or any durable message broker merely to wait for a KDF worker.**

A durable queue can:

- Persist messages to disk/replicas/backups.
- Be readable by multiple operators/services.
- Retain payloads after a request times out.
- Retry or replay jobs.
- Write messages into dead-letter queues.
- Expose payloads via tracing/debug tooling.

Encrypting the payload does not eliminate risk: you still have key management, decryption permissions, retention, and replay. Candidate passwords are ephemeral secrets and must not become messages outliving the request.

### Better KDF Queue Approaches

- **In-process bounded queue:** passwords exist only in auth process memory for the needed duration; cap workers/queue and never dump payloads.
- **Ephemeral worker tasks:** if using separate workers, pass only over protected channels with short TTL and zero persistence; carefully evaluate trust boundaries.
- **Durable queues:** use for non-password metadata/jobs, such as sending confirmed notifications, cleaning up artifacts, or aggregate stats; never queue candidate passwords.

Python and many runtimes do not guarantee immediate erasure of all string copies from memory. Minimize lifetime, limit copies, avoid logs/traces/core dumps, and run workers with least privilege.

## 9. Backpressure and Overload Responses

When the queue is full or the worker pool is out of slots, you can:

- Fail fast with HTTP `429` if it is a caller/rate-policy limit.
- Return `503 Service Unavailable` when the KDF service is generally overloaded.
- Send a sensible `Retry-After` if clients can retry cleanly.
- Use client-side jitter/backoff to avoid synchronized retries.
- Never reveal whether an account exists in the response body.

**Never return `200` saying "wrong password" just to mask overload** if that misleads users and triggers resets/support tickets. Equally, never disclose "this account exists but the KDF queue is full." Responses should convey service state consistently without exposing account identity.

### Retry Storms

If 1,000 requests receive `503` together and clients retry immediately, the system gets another 1,000 requests before recovering. Use:

1. Backoff with jitter.
2. Client/gateway retry budgets.
3. Never infinitely retry password logins.
4. Appropriate `Retry-After` where possible.
5. Idempotency/flow handling for state-changing steps.
6. Alerts when rejection/retry rates spike.

A password verification request can usually be retried from scratch if no session was issued and no state changed; however, **never cache an old password MATCH result to skip running the KDF again**. To deduplicate within a single flow, use a short-lived challenge/request ID bound to version and purpose, never sharing verify outcomes across independent logins.

## 10. Fairness and Preventing One Tenant From Occupying All KDF Slots

A single global FIFO queue can be filled by one large tenant or bot. Options:

| Strategy | How It Works | Considerations |
| --- | --- | --- |
| **Per-tenant quota** | Caps in-flight/waiting jobs per tenant | Prevents large tenants from monopolizing |
| **Per-source rate limit** | Caps by IP/prefix/ASN or trusted source | NAT and IP rotation can cause false positives/bypasses |
| **Weighted fair queue** | Allocates slots by tenant/priority weights | Needs clear policies and anti-starvation |
| **Round-robin** | Alternates across tenants/queue classes | Relatively fair, simple |
| **Per-account throttle** | Curbs attempts targeting specific accounts | Must avoid lockout DoS against victims |
| **Global hard cap** | Caps total KDF concurrency | Final guardrail for RAM/CPU |

**A global cap remains mandatory** even with per-tenant quotas. Summed quotas must not exceed cluster capacity. Never let account lockouts or email-based quotas become a tool for attackers to lock out users; balance rate limits, risk signals, and MFA/step-up.

### Priority Must Not Bypass Security

Password resets or account recovery may warrant priority so legitimate users can regain access. However, if reset priority is too high, attackers can spam reset flows to hog workers. Therefore:

- Prioritize only after cheaply verifying proof/grant.
- Limit per account/tenant and system-wide.
- Use a queue class with its own quota while still subject to the global cap.
- Never skip KDF or MFA due to priority.
- Enforce job deadlines/expiry and recheck the grant before committing.

## 11. Queue Timeouts and Job Expiry

A job may become invalid before a worker runs it:

- The user changed their password while the login waited.
- The reset token expired or was already consumed.
- The account was disabled or a compromise flag was just set.
- The credential version changed due to lazy rehash or password change.
- The request timed out and the client stopped waiting.

Therefore, skip expired jobs before KDF if the request context is gone; after a valid match, **recheck credential version, auth epoch, and account state before issuing a session**. A verify against an old verifier might MATCH yet no longer authorize login.

Queue wait deadlines and KDF execution deadlines are two separate things. Cancelling an HTTP request does not necessarily stop a KDF already executing inside a thread/native library.

## 12. Cancellation: A Cancelled Request Does Not Mean the KDF Stopped

A common concurrency bug in async code:

```python
# INCORRECT PSEUDOCODE: illustrates a cancellation bug.
async def verify(password, phc):
    async with semaphore:
        return await asyncio.to_thread(hasher.verify, phc, password)
```

If the coroutine is cancelled, `async with` can exit and release the semaphore while the thread/native KDF keeps running. A new request grabs the released slot; actual running KDF operations can **exceed the semaphore limit**.

Principles:

- Release the slot only when **the KDF work truly finishes**, not when the client disconnects.
- If using an executor, attach the release callback to the completion of the inner future.
- Use `asyncio.shield()` or equivalent so request cancellation does not cancel the future in a way that breaks accounting.
- If a library supports true cancellation, verify native behavior; never assume cancelling a coroutine kills a thread.
- An HTTP-layer timeout is not a KDF CPU timeout.
- On shutdown, await/account for in-flight KDFs per policy rather than dropping accounting.

### Bounded Executor Example in Python

The example below shows a worker pool where total running + waiting jobs are bounded by a semaphore. `ThreadPoolExecutor` has an internal queue, but total submitted futures cannot exceed `MAX_INFLIGHT`, so the effective queue is also bounded.

```python
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


KDF_WORKERS = 8
MAX_WAITING = 4
MAX_INFLIGHT = KDF_WORKERS + MAX_WAITING

executor = ThreadPoolExecutor(
    max_workers=KDF_WORKERS,
    thread_name_prefix="password-kdf",
)
slots = threading.BoundedSemaphore(MAX_INFLIGHT)
hasher = PasswordHasher()


class KdfCapacityExceeded(Exception):
    pass


def verify_sync(phc: str, password: str) -> bool:
    try:
        return hasher.verify(phc, password)
    except VerifyMismatchError:
        return False


async def verify_bounded(phc: str, password: str) -> bool:
    # Admission does not wait indefinitely; apply backpressure immediately if out of slots.
    if not slots.acquire(blocking=False):
        raise KdfCapacityExceeded()

    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(
            executor, verify_sync, phc, password
        )
    except BaseException:
        slots.release()
        raise

    # Release only when the KDF future actually completes.
    future.add_done_callback(lambda _completed: slots.release())

    # If the request coroutine is cancelled, KDF may keep running.
    # shield keeps the inner future alive and the callback preserves accounting.
    return await asyncio.shield(future)
```

**Limitations of the example:**

- This is an illustrative pattern; orchestration still needs PHC/cost preflight, input size checks, rate limits, timeouts, account state, and MFA.
- `MAX_INFLIGHT` bounds jobs submitted to the executor, covering running workers plus maximum waiting tasks. If `MAX_WAITING=0`, admission succeeds only when a worker slot is free.
- `ThreadPoolExecutor` is only one option. Benchmark the KDF library, Python GIL/native implementation, and actual CPU scheduling.
- `asyncio.shield()` does not stop the KDF when a request is cancelled; it prevents the future from being cancelled with the coroutine. This is intentional so slots are not released early.
- When the process shuts down or the event loop closes, manage completion callbacks and executor lifecycle; never call `shutdown(wait=False)` and assume all KDFs stopped.
- Python strings offer no zeroization guarantees. Never log `password`, `phc`, future arguments, or exception payloads.
- Do not share `hasher` if your specific library version does not guarantee thread safety; check version documentation and instantiate per worker if needed.

## 13. Async Web Servers: Never Run KDF Directly on the Event Loop

In ASGI/async frameworks, calling a blocking KDF function directly on the event loop can stall every coroutine on that loop:

```python
# WRONG in an async request handler:
async def login(password, phc):
    ok = hasher.verify(phc, password)  # blocking KDF on the event loop
    return ok
```

Offloading KDFs to a thread/process worker lets the event loop continue handling networking and other requests, yet **does not automatically impose a capacity limit**. `asyncio.to_thread()` or the default executor can have an internal queue unconstrained by application budgets. Use bounded admission like the example above or a dedicated KDF worker service with explicit limits.

### Process Pool or Thread Pool?

| Option | Pros | Cons |
| --- | --- | --- |
| Thread pool | Low data-passing overhead, easy integration with native KDFs | GIL/library behavior, thread cancellation, shared memory, and thread safety |
| Process pool | Process isolation, can utilize multiple Python cores | Serializing/copying passwords across processes, higher baseline memory, complex process lifecycle |
| Dedicated KDF service | Centralized budget management | Network hop, extra trust boundary, must not send plaintext over durable brokers |
| In-process native library | Low latency | Must bound concurrency inside each process/pod |

There is no single best choice for every stack. Choose based on benchmarks and how the library executes KDFs; keep candidate passwords in memory in as few places as possible.

## 14. Do Not Use Distributed Queues to Turn Passwords Into Durable Jobs

A "scale workers with Kafka" architecture can seem appealing at high traffic, but if the message is:

```json
{
  "account_id": "123",
  "password": "cleartext-candidate",
  "operation": "verify"
}
```

then the password has become durable data in brokers, replicas, backups, consumer logs, and dead-letter queues. Encrypting the message does not erase key-access/replay/retention risks.

**Never use Kafka/Redis/SQS/RabbitMQ durable queues to hold plaintext passwords or encoded/encrypted passwords simply to wait for KDF.** If you need separate KDF workers:

- Use short-lived RPC/channels with service-to-service authentication, TLS, and least privilege.
- Cap request bodies, memory, timeouts, and in-flight work on both caller and worker.
- Never persist payloads, log bodies, or include them in traces.
- Never arbitrarily retry/replay password payloads.
- Only KDF workers should receive candidates; output should be only the needed result/metadata.
- Check credential version before issuing a session.

A remote KDF service can improve isolation/capacity, but it also handles plaintext passwords and requires strict protection. Never route passwords through a durable queue just to add more workers.

## 15. Multiple Processes/Pods: Local Semaphores Are Not Global Limits

Suppose each pod has:

```text
KDF_WORKERS = 8
MAX_WAITING = 4
MAX_INFLIGHT = 12
```

With 2 pods, maximum admitted jobs total 24. When the autoscaler scales to 12 pods, the total becomes 144. **A local semaphore bounds only a single process**, not the entire cluster.

### Total Cluster Budget

If each pod has a RAM budget for 8 Argon2id operations, 12 pods can run 96 operations. At `memory_cost=64 MiB`, estimated algorithmic memory is:

\[
12 \times 8 \times 64\ \text{MiB}=6144\ \text{MiB}=6\ \text{GiB}
\]

That is the total across pods, not one process. If cluster node capacity, CPU quotas, or downstream auth dependencies are insufficient, scaling out can **overload the system more broadly** instead of clearing the backlog.

### Two Layers of Limits

1. **Per-pod hard cap:** protects individual pod RAM/CPU even if the central limiter fails.
2. **Cluster/global budget:** protects total KDF capacity, downstream dependencies, and fairness across pods/tenants.

A simple formula:

\[
C_{\text{cluster}} \leq \min
(C_{\text{RAM}}, C_{\text{CPU}}, C_{\text{latency}}, C_{\text{policy}})
\]

Then divide `C_cluster` into per-pod budgets based on maximum replicas or bounded dynamic allocation.

### Safe Configuration Practices

- Set `maxReplicas`/replica ceilings and compute `replicas × perPodKdfLimit`.
- Per-pod limits must fit the pod's own memory limit, not just node RAM.
- During rolling deployments, count old and new pods running concurrently.
- When HPA adds replicas, global budgets do not grow unless cluster CPU/RAM grew accordingly.
- If a node is evicted or a pod restarts, running requests may be interrupted; client retries must use backoff.
- Never set per-pod concurrency based on total cluster RAM and multiply it across every pod.

## 16. Global Concurrency Limiters: When to Use Them and What Are the Risks?

A global limiter can issue tokens/slots cluster-wide:

```mermaid
flowchart TD
    A[Pod A] --> L[Global KDF budget]
    B[Pod B] --> L
    C[Pod C] --> L
    L -->|Grant slot| W[Run bounded KDF]
    L -->|No slot| R[Reject or bounded wait]
    W --> D[Release slot after actual completion]
    D --> L
```

The benefit is total concurrency never exceeds the budget even when HPA adds pods. However, a limiter over Redis/DB/network has failure modes:

- **Central store unavailable:** if all pods fail open, the global cap vanishes.
- **Lease expires while KDF is still running:** the slot may be re-issued and total KDFs exceed budget.
- **Pod crashes before releasing:** the slot leaks until the lease expires.
- **Network partition:** pods disagree on which slots were granted or revoked.
- **Duplicate release:** counters can drift over limit if releases are not idempotent.
- **Central bottleneck:** every login calls the limiter, adding latency and a choke point.

If using distributed leases, design unique token IDs, appropriate lease durations, fencing/versions, idempotent releases, renewal for long jobs, and a fail-closed/degraded policy. **Lease timeout does not prove the KDF stopped.** If a pod loses connectivity while a native thread keeps running, re-granting the slot on lease expiry can oversubscribe real resources.

A simpler and often easier-to-verify approach is **per-pod hard caps + max replica ceiling** to bound worst-case totals. Use a global limiter when you genuinely need a tight cluster budget and can thoroughly verify lease/failure semantics.

## 17. Autoscaling on Queue Depth Without Triggering a KDF Storm

HPA can scale on CPU, memory, request rate, or queue depth. Scaling solely on queue depth:

1. Queue grows during a login burst.
2. HPA adds pods.
3. Each pod brings additional KDF worker slots.
4. Total KDF concurrency spikes rapidly.
5. CPU/RAM or DB/secret dependencies exceed capacity.
6. Pod restarts/timeouts trigger client retries, pushing queues higher.

**An autoscaler is not a rate limiter.** Scaling should increase capacity only when physical resources and downstream budgets exist.

### Scaling Signals

| Signal | Used For | Limitations |
| --- | --- | --- |
| Queue depth | Detecting backlog | Brief spikes can over-scale |
| Queue wait p95/p99 | Measuring user experience | Lag before scaling reacts |
| CPU utilization | Detecting CPU-bound KDFs | Argon2id may be RAM/memory-bandwidth bound |
| Memory pressure | Protecting against OOM | Do not wait until near OOM to scale |
| KDF worker occupancy | Measuring slot usage | Sustained 100% occupancy requires backpressure |
| Rejection rate | Detecting insufficient capacity | Do not scale just because attackers send traffic |
| Validated demand | Separating legitimate traffic from abuse | Cannot always be cleanly separated before KDF |

### Autoscaling Guardrails

- Set max replicas from the **total cluster budget**, not just cloud quotas.
- Keep per-pod KDF caps fixed or tied to actual memory limits.
- Use cooldown/stabilization windows to prevent oscillation.
- Scaling web/API tiers does not require scaling the KDF tier identically; isolate worker capacity if needed.
- Never scale on raw request counts while ignoring rate-limit/abuse signals.
- When KDF saturation is bot-driven, load shedding and rate limiting are usually better than endless scaling.
- Test rolling deploys, pod termination, and graceful shutdown with KDFs in flight.

## 18. Queueing Theory: Using Little's Law and Utilization Properly

Little's Law:

\[
L=\lambda W
\]

Where:

- `L`: average number of jobs in the system (running + waiting).
- `λ`: average throughput / job arrival rate in steady state.
- `W`: average time a job spends in the system (queue wait + service time).

Example: if the system completes an average of 40 verifies/second and each job spends 0.2 seconds on average in queue + worker:

\[
L=40 \times 0.2=8\ \text{jobs}
\]

This is the **average number of jobs**, not maximum concurrency or queue capacity. If arrival rate exceeds serving capacity for long, the queue grows and the system leaves steady state; Little's Law does not make an unbounded queue safe.

### Utilization

With `C` workers and average service time `S`, ideal saturation throughput is roughly:

\[
\mu \approx \frac{C}{S}
\]

Utilization:

\[
\rho=\frac{\lambda S}{C}
\]

As `ρ` approaches 1, variance in arrivals and service time causes queue wait and p99 latency to spike sharply. Target operating utilization well below 100% to keep headroom for bursts, variance, and hash/rehash work.

Hypothetical example:

```text
Workers C                  = 8
Average service time S     = 0.1 seconds
Ideal saturation rate μ    = 8 / 0.1 = 80 KDF jobs/second

Arrival rate λ             = 50 jobs/second
Utilization ρ              = 50 × 0.1 / 8 = 0.625 = 62.5%
```

Ideal figures omit CPU throttling, RAM contention, p99 service time, dummy verifies, rehashes, DB waits, and request overhead. Benchmarks must establish the **safe operating point**, not just the theoretical maximum.

### Separate Queue Wait From KDF Time

A 400 ms login latency may break down as:

```text
HTTP + DB lookup + preflight       30 ms
KDF queue wait                    150 ms
Argon2id verify                   180 ms
MFA/session checks                 40 ms
Total                             400 ms
```

Looking only at total latency might mislead you into lowering Argon2id cost when the bottleneck is queue wait. Measure each phase separately to know whether to add capacity, curb bursts, tune queue policy, or optimize DB queries.

## 19. Separate Queue Classes for Verify, Hash, Rehash, and Recovery

Different KDF job types have different urgency and impact:

| Job Class | Example | Suggested Policy |
| --- | --- | --- |
| **Login verify** | Candidate password during login | Strict admission, clear latency budget |
| **Registration hash** | Creating verifier for a new account | Separate quota; never starve logins |
| **Password change/reset hash** | Creating new verifier after valid proof | Controlled priority, deadline, and proof validation |
| **Lazy rehash** | Raising cost after password MATCH | Deferrable under high load if policy allows |
| **Dummy verify** | Masking timing/account enumeration | Subject to global KDF budget and rate limits |
| **Migration/admin** | Verifier conversion tasks | Small batches, maintenance windows, low quota |

### Preventing Starvation

If the login queue always has absolute priority, legitimate password resets could wait forever. If resets always have absolute priority, attackers could spam reset flows. A design can use:

- Small reserved capacity for recovery flows with verified proof.
- Login queue with quotas and a global cap.
- Rehash queue that defers or runs only with spare headroom.
- Migration queue with low limits, pauseable.
- Weighted fair scheduling so all classes make progress.

**Never use priority to skip authorization checks.** Resets must verify the token/grant matches the exact account/purpose before claiming a KDF slot; MFA and session policies still apply after KDF.

### Lazy Rehash Must Not Create Durable Password Jobs

Lazy rehash needs the just-verified candidate password. Once the request finishes, the system should no longer store plaintext to run later in a long-lived queue. Options:

- Run rehash inline within the same request if budget and deadline permit.
- Defer rehash to the next login, keeping the old verifier on the verify allowlist.
- If a dedicated flow is architected, use only short-lived ephemeral in-memory tasks without persisting candidates; carefully audit cancellation, memory, and credential-version races.

Never use rehash to replace a compromised password; require the user to set a new password via recovery policy.

## 20. Queues and Credential Versions: Never Issue Sessions From Stale Jobs

A login may sit in the queue while the user changes their password on another node:

```text
T0: Login request reads H0, credential_version=7.
T1: Request waits in KDF queue.
T2: User resets password to H1, version=8, auth_epoch=9.
T3: Old job is picked up by worker, verifies old password against H0 -> MATCH.
T4: If app issues session immediately -> revoked password still logs in.
```

**KDF MATCH does not mean the credential is still current.** After a successful verification, check:

- Current `credential_version` still matches the verified version.
- `auth_epoch` / security event version is still valid.
- Account is still active, not disabled/locked/compromised.
- Forced-change and MFA policies are still enforced.
- If rehashing, use CAS against the old verifier/version so the new password is not overwritten.

If the version changed while waiting or verifying, return a stale outcome per policy and require a fresh flow. Never infinitely retry KDF against the new credential; retries must be bounded and re-admitted.

### Rehash Queues and CAS

Lazy rehash may verify H0 and then hash H1. If a password reset commits H2 first, the rehash CAS must fail:

```sql
UPDATE password_credentials
SET password_verifier = :new_phc,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :old_phc
RETURNING credential_version;
```

**Never issue an unconditional UPDATE** after a job finishes following a long wait. Queues do not eliminate races; wait time widens the staleness window.

## 21. Capacity Planning by Pod and Node

Example pod:

```text
Memory limit:                   1536 MiB
Baseline peak (no KDF):          384 MiB
Operational reserve:             384 MiB
Measured KDF peak per job:         72 MiB

KDF memory budget:
    1536 - 384 - 384 = 768 MiB

RAM-derived KDF ceiling:
    floor(768 / 72) = 10 jobs
```

Start benchmarking at concurrency below 10, such as 6 or 8, and measure p95/p99 and CPU throttling. This is an **illustrative example**, not a universal configuration recommendation.

### Multi-Layer Capacity Accounting

| Scope | Question |
| --- | --- |
| **Process** | How many KDF threads/processes run inside one runtime? |
| **Pod/container** | Do total RSS and KDF peak stay within the memory limit? |
| **Node** | Are other pods contending for CPU/RAM/memory bandwidth? |
| **Cluster** | Does total KDF concurrency stay within approved capacity? |
| **Downstream** | Can DB, Redis limiter, secret manager, and session store sustain the throughput? |
| **Region** | Would failover concentrate all traffic into one region/pool? |
| **Deployment** | Do rolling updates/blue-green deploys temporarily double pods? |

**Never set concurrency based solely on the pod memory limit.** A pod may have enough RAM while the node suffers CPU throttling; the cluster may have enough RAM while the DB primary or rate limiter bottlenecks.

## 22. Load Testing: Benchmark Real Configurations, Never Guess

A meaningful benchmark must reflect production configurations and patterns:

1. Use the same KDF library version, runtime, CPU architecture, container limits, and kernel as production.
2. Test every supported algorithm/cost: Argon2id, scrypt, bcrypt, legacy PBKDF2.
3. Test verify and hash separately; also measure lazy rehash (verify + hash).
4. Step concurrency up: 1, 2, 4, 8, 12, 16... until hitting SLO or resource limits.
5. Simulate bursts, steady-state, retries, non-existent accounts/dummy verifies, and wrong passwords.
6. Run on nodes/pods with competing workloads, not an idle benchmark box.
7. Measure queue wait, service time, p50/p95/p99, throughput, peak RSS, CPU throttling, OOMs, and errors/rejections.
8. Repeat during rolling deploys, autoscale, and failover.
9. Pick a safe operating point with headroom; record configuration, environment, library versions, and benchmark date.

### Sample Benchmark Log Table

| Algorithm / cost | Workers | Queue cap | Throughput | KDF p95 | Queue p95 | Peak RSS | CPU throttle | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Argon2id policy A | 2 | 1 | Measure live | Measure live | Measure live | Measure live | Measure live | Pending evaluation |
| Argon2id policy A | 4 | 2 | Measure live | Measure live | Measure live | Measure live | Measure live | Pending evaluation |
| Argon2id policy A | 8 | 4 | Measure live | Measure live | Measure live | Measure live | Measure live | Pending evaluation |
| scrypt policy B | 4 | 2 | Measure live | Measure live | Measure live | Measure live | Measure live | Pending evaluation |
| bcrypt/PBKDF2 legacy | 8 | 4 | Measure live | Measure live | Measure live | Measure live | Measure live | Pending evaluation |

Never fill in hypothetical numbers as if benchmarked. Different costs and hardware yield different results.

### Test Both Overload and Recovery

Load testing is not just about finding maximum throughput. Verify:

- When the queue is full, the service rejects within a bounded time.
- When load drops, queues drain and latency recovers.
- Client retries use backoff without creating a retry storm.
- In-flight KDFs never exceed the cap even when callers cancel.
- No OOMs occur at the approved concurrency.
- HPA never raises total concurrency beyond the global budget.
- Pod termination never releases semaphores prematurely.
- Legitimate logins are not starved by other tenants or job classes.

## 23. Observability: Which Metrics Are Required?

A KDF dashboard should include at minimum:

| Metric | Meaning |
| --- | --- |
| `kdf_inflight` | KDF operations actually executing |
| `kdf_capacity` | Total configured slots |
| `kdf_queue_depth` | Waiting jobs |
| `kdf_queue_wait_seconds` | Wait time before KDF |
| `kdf_execution_seconds` | KDF execution time |
| `kdf_rejected_total` | Requests rejected due to exhausted slots |
| `kdf_timeout_total` | Job/request timeouts |
| `kdf_cancelled_waiter_total` | Callers cancelled while KDF kept running |
| `kdf_completion_after_cancel_total` | KDFs completing after caller departed |
| `kdf_memory_peak_bytes` | Process/container peak memory |
| `kdf_worker_utilization` | Fraction of workers busy |
| `kdf_cpu_throttled_seconds` | CPU throttling |
| `kdf_rehash_deferred_total` | Lazy rehashes deferred per policy |
| `kdf_cost_rejected_total` | Verifier costs exceeding resource bounds |
| `kdf_version_conflict_total` | Credentials changed during queueing/verifying |

### Metrics by Algorithm and Cost

Group by **algorithm family** and approved policy ID to spot slower legacy verifiers or latency shifts from new costs. Avoid high-cardinality labels like account ID/email/full IP; never put passwords, PHCs, salts, peppers, or tokens into metric labels.

Never record raw verifiers in traces/spans. Spans should contain only:

- operation: `password_verify` / `password_hash` / `password_rehash`.
- algorithm family and policy ID.
- queue wait/duration and outcome class.
- credential version if tracking races, without PHC.
- internal request ID and pseudonymous tenant per policy.

**Never distinguish existing/non-existing accounts in public metrics or responses.** Internal telemetry may categorize for investigation under proper access and retention controls.

## 24. Alerts and Operational Thresholds

Thresholds must come from baselines/load tests and SLOs, not a single universal number. Alertable conditions:

- Sustained high KDF worker occupancy.
- Queue depth rising across multiple measurement windows.
- Queue wait p95/p99 breaching latency budget.
- Anomalous rise in rejection rate or rising alongside login failures.
- Memory pressure/working set nearing limits, OOM kills.
- CPU throttling rising or throughput dropping while arrival rate rises.
- Rising completion-after-cancel counts, indicating client timeouts while KDFs keep running.
- One tenant/IP/ASN occupying most queue slots.
- Sustained rise in deferred rehashes after a cost rollout.
- Sudden spike in cost-rejected or invalid verifiers.
- HPA hitting max replicas while queues fail to drain.
- Redis/global limiter unavailable or slot leases leaking.

Alerts should point to actions: load shedding, throttling migration/rehash queues, adjusting autoscaling, scaling approved capacity, or triggering incident response. **Never automatically lower Argon2id memory cost just because of a latency alert** without a security impact review.

## 25. Graceful Shutdown and Deploys

When a pod terminates during a rolling deployment:

1. Stop accepting new KDF jobs.
2. Stop admitting requests to queues; return backpressure or let the load balancer drain.
3. Track running jobs and wait within the configured shutdown grace period.
4. If the grace period expires, handle unfinished jobs per policy; never assume threads/native KDFs are killed instantly.
5. Ensure slot accounting is neither released prematurely nor left corrupted.
6. Never persist candidate passwords to "resume jobs on another pod."
7. Clients retry with backoff and must re-run authentication against the current credential.

If a process is killed abruptly, the OS reclaims process memory while client requests may retry. That does not mean a session was issued or a credential changed. For password resets, transactions/CAS determine commits; never rely on unconfirmed queue worker results.

## 26. KDF Queues and Rate Limiters During Dependency Failures

An auth service may depend on Redis/global limiters, DBs, KMS/pepper services, and session stores:

| Failed Dependency | Risk | Handling |
| --- | --- | --- |
| DB credential read | Unknown current verifier/version | Never verify against stale cached verifiers if policy requires freshness |
| Redis rate limiter | Possible loss of abuse controls | Local hard caps + degraded rate policy; no unbounded fail-open |
| Global KDF limiter | Unknown cluster budget | Retain per-pod hard caps, tighten admission, or reject |
| Pepper/KMS | Cannot execute scheme properly | Fail closed; never verify without pepper |
| Session store | Password MATCHed but cannot safely create/manage session | Never issue full session via a fallback lacking revocation |
| Audit sink | Loss of activity trail | Bounded buffer/outbox per policy; privileged actions may be blocked |

**KDF queues must never turn a dependency failure into an authentication bypass.** If the exact verifier cannot be verified or mandatory policies cannot be upheld, return a controlled temporary error.

## 27. Dummy Verification and Queue Budgets

Some systems run dummy KDFs for non-existent accounts to reduce timing differences. Dummy verify:

- Consumes the same CPU/RAM class as normal verification under the same policy.
- Can be abused for DoS via many fake identifiers.
- Can generate higher-than-expected load if left outside KDF admission.
- Does not by itself make the entire HTTP request constant-time.

Dummy KDFs must pass through rate limits, bounded pools, and global capacity. Do not generate a fresh expensive dummy verifier per request; do not pick a cost so low that timing diverges widely; and do not run unbounded highest-cost dummy work that lets attackers exhaust RAM.

**Select dummy policy via threat model and benchmarking**, then test timing across existing/non-existing accounts, rate limiting, and KDF saturation. Public responses should remain uniform regarding account existence.

## 28. Practical Scenarios

### Scenario A — HPA Multiplies Concurrency Severalfold

Each pod allows 8 Argon2id verifies; HPA scales from 2 to 10 pods. Total in-flight can jump from 16 to 80.

**Analysis:** a local semaphore is not a global cap. Compute worst-case across max replicas and cluster RAM/CPU; enforce per-pod caps, replica ceilings, or a global limiter with verified lease semantics.

### Scenario B — Unbounded Queue Holds Passwords in Memory

A bot sends floods of login requests. The queue accepts them all and holds candidate passwords for several minutes.

**Analysis:** the backlog acts as a long-lived secret store and creates memory pressure. Cap queue depth/wait, fail fast, rate limit, and never persist payloads.

### Scenario C — Semaphore Released When Coroutine Cancels

Client times out after 100 ms; the native Argon2id thread runs for 200 ms. The coroutine exits and frees the slot, and a new request grabs it.

**Analysis:** concurrency accounting undercounts actual KDFs. Release slots on inner future completion, not on the request task; test cancellation.

### Scenario D — KDF Running on the Event Loop

An async endpoint calls `hasher.verify()` directly. While the KDF runs, the event loop cannot process other requests.

**Analysis:** offload KDFs to a bounded thread/process pool; do not use an unbounded-queue default executor alone.

### Scenario E — Retry Storm After 503

The gateway rejects 500 logins at once. Mobile clients retry immediately, generating 500 more requests.

**Analysis:** backoff+jitter, retry budgets, and Retry-After. Never cache password MATCH results to skip KDFs on later logins.

### Scenario F — Rehash Doubles Workload

After raising the work factor, every old login runs verify then rehashes with the new Argon2id. Peak logins saturate the KDF pool.

**Analysis:** budget both KDFs, enforce rehash quotas, and defer storage upgrades under heavy load if policy permits. Compromised passwords still require an actual change.

### Scenario G — Large Tenant Fills the Entire Queue

One tenant sends 70% of requests and fills all waiting slots.

**Analysis:** per-tenant quotas, weighted fair scheduling, global hard caps, and starvation monitoring. Never turn quotas into an account lockout mechanism.

### Scenario H — Global Lease Expires Before KDF Finishes

A pod loses connection to Redis; the lease expires while native KDF keeps running. The limiter grants the slot to another pod.

**Analysis:** lease expiry does not prove the worker stopped. Design fencing/renewal and local hard caps; when guarantees cannot hold, shed admission or fail closed.

### Scenario I — DB Replica Lag While Waiting in Queue

Login reads verifier version 7 and enters the queue. Password reset commits version 8. The queued job runs and MATCHes.

**Analysis:** recheck credential_version/auth_epoch after verify; never issue a stale session. Never retry infinitely.

### Scenario J — Dummy Verify Abused

A bot sends thousands of random emails to force the system to run dummy Argon2id operations.

**Analysis:** pre-KDF limiters, dummy jobs sharing worker/global budgets, bounded queues, and monitoring unknown-identifier load.

### Scenario K — Reset Queue Priority Set Too High

Attackers spam password resets, causing legitimate logins to wait indefinitely because the reset queue has strict priority.

**Analysis:** verify proof before admission, enforce separate quotas, bounded reserved capacity, and weighted fairness; never drop MFA/recovery checks.

### Scenario L — Lowering Memory Cost to Cure OOM

A node OOMs at concurrency 24. Operations lowers Argon2id memory cost for all new verifiers without bounding concurrency.

**Analysis:** the root cause is capacity/admission. Lowering cost weakens offline guessing protection and fails to stop queue storms; set concurrency from measured memory budgets, load shed, and scale safely.

### Scenario M — Durable Queue Holding Passwords

To scale workers, the app sends Base64 passwords into Kafka. Messages remain in backups and dead-letter queues.

**Analysis:** passwords become durable data and replayable. Move to bounded in-process or protected ephemeral channels; durable queues may hold only secret-free metadata.

### Scenario N — Rolling Deploy Doubles Worker Count

During a deploy, 8 old pods and 8 new pods run simultaneously for a few minutes, each with 8 workers.

**Analysis:** capacity temporarily nearly doubles. Account for max surge, KDF draining, and global caps; coordinate HPA and rollouts.

## 29. Production Checklist Table

| Question | Passing Criterion |
| --- | --- |
| Has every KDF/cost been benchmarked? | p50/p95/p99, RSS, CPU, and throughput recorded |
| Has RAM been sized for concurrency? | Includes baseline, per-job peak, and reserve |
| Are scrypt `N,r,p` calculated correctly? | Not confused with Argon2id `m,t,p` |
| Are legacy bcrypt/PBKDF2 CPU costs measured separately? | Legacy verifier capacity budgeted |
| Do verify, hash, dummy, and rehash share a budget? | No unbounded KDF paths exist |
| Is the worker pool bounded? | Worker and in-flight counts have hard caps |
| Does the queue bound depth and wait time? | No unbounded backlogs |
| Is admission placed before KDF? | Rate limits, preflight, semaphore |
| Are anomalous PHC costs blocked before allocation? | Resource bounds/allowlists enforced |
| Is plaintext kept out of durable queues? | No password payloads in brokers/DLQs |
| Does async cancellation account properly? | Slots released only after KDF completion |
| Is KDF kept off the event loop? | Bounded workers/threads/processes |
| Are per-pod and cluster budgets set? | HPA cannot multiply concurrency past capacity |
| Are replica/max-surge ceilings defined? | Rolling deploys fit worst-case budget |
| Do global leases handle expiry/partitions? | Fencing, idempotent release, and local caps |
| Is fairness enforced across tenants/job classes? | No starvation or tenant monopolization |
| Are backpressure and retry policies in place? | 429/503, jitter, Retry-After, retry budgets |
| Are credential version/auth epoch rechecked? | Stale jobs never issue sessions |
| Does lazy rehash use CAS? | Cannot overwrite password changes/resets |
| Can rehashes defer under high load? | Clear policy, does not affect forced resets |
| Is graceful shutdown implemented? | Drains queues, accounts for in-flight KDFs |
| Does dummy verify have a budget? | Fake identifiers cannot cause KDF DoS |
| Are queue/KDF/memory/cancel metrics collected? | Wait and execution observed separately |
| Are alerts tied to SLOs? | Never auto-lower work factors to handle overload |
| Are load/chaos tests run? | Bursts, cancels, HPA, outages, and recovery tested |

## 30. Work Factor Rollout and Controlling Rehash Storms

Increasing Argon2id memory cost or migrating legacy verifiers to a new algorithm changes KDF workloads. New configs do not alter already-stored verifiers; successful logins may run **verify under old cost followed by rehash under new cost**, meaning two KDF operations per request.

A controlled rollout:

1. Benchmark the new policy and determine RAM/CPU/concurrency budgets before release.
2. Deploy support for **verifying both old and new hashes** to all nodes before any node generates new hashes.
3. Canary signup, reset, password change, and login across every node class/region.
4. Enable the new hash creation policy on a small slice; watch KDF duration, queues, memory, and errors.
5. Enable lazy rehash with quotas; defer under heavy load if policy allows.
6. Expand rollout gradually with capacity; retain legacy verification allowlist during migration.
7. Monitor verifier distribution by algorithm/cost without logging full PHCs.

### Never Bulk-Rehash From Old Database Hashes

You cannot compute a new Argon2id hash from an old bcrypt/PBKDF2 verifier without the candidate password. **Stored hashes cannot be reversed to recover passwords.** Conversion can occur only after the right password is verified during login, or through a proof-verified reset flow.

Never create a background job storing plaintext passwords to "rehash everything overnight." Lazy rehash should run inline on verified requests with budgets and CAS; if budget is unavailable, wait until the next login. If a password was compromised, rehashing the same old password does not remediate the compromise.

### Rehash Storms

After a policy upgrade, many legacy accounts log in within the same window:

```text
One login needing rehash:
    verify old PHC  -> costs 1 KDF
    hash new PHC    -> costs 1 more KDF

100 concurrent eligible logins:
    can generate 200 KDF operations, excluding wrong/dummy logins
```

Controls:

- Give rehash a separate quota or queue class without storing passwords in durable queues.
- Rehash only after MATCH; never hash wrong passwords.
- Create new hashes only when slots/budget exist; if deferred, keep old verifiers on the verify allowlist.
- CAS on `credential_version` and old verifier to avoid overwriting recent password changes.
- Never alter `password_changed_at`, forced-change flags, or auth epoch merely for storage rehashing.
- Never silently lower old work factors to shrink queues; tune capacity/admission first.

## 31. Queueing and Concurrency Test Suite

Tests should use synthetic passwords, valid PHC fixtures, and an isolated benchmark environment:

```text
01. A KDF job is admitted when a slot is available.
02. KDF worker count never exceeds the hard cap.
03. Submitted jobs (running + waiting) never exceed MAX_INFLIGHT.
04. Full queue -> rejection/backpressure within bounded time.
05. Queue wait timeout -> job never starts past deadline.
06. Password body exceeding byte limit -> rejected before KDF.
07. Rate limit blocks attempts before claiming a KDF slot.
08. Malformed PHC -> fails closed before KDF.
09. Argon2id m exceeding bounds -> COST_REJECTED before allocation.
10. scrypt N/r/p violating policy -> rejected before KDF.
11. Legacy bcrypt/PBKDF2 uses proper adapter and dedicated CPU budget.
12. Verify mismatch is still counted toward KDF in-flight.
13. Dummy verify is subject to the same admission and global cap.
14. Registration hash obeys KDF quota.
15. Password reset hash obeys quota and proof validation.
16. Lazy rehash counts both verify + hash against capacity.
17. Rehash defers when pool is full if policy allows.
18. Migration/admin queue pauses during login peaks.
19. One tenant cannot consume all global slots.
20. Per-IP limiter does not broadly lock out NAT users outside policy.
21. Per-account throttle cannot be weaponized to DoS/lock out victims.
22. Clients receive appropriate 429/503 when capacity is exhausted.
23. Retry-After/backoff/jitter prevents retry storms.
24. Async handlers never run blocking KDFs on the event loop.
25. Caller cancellation never releases slot before KDF completion.
26. Future completion after caller cancel releases exactly one slot.
27. Executor submission failure releases slot exactly once.
28. Executor shutdown drains/tracks in-flight KDFs.
29. Thread/process pool never exceeds worker cap under high load.
30. HPA scale-out never exceeds cluster concurrency budget.
31. Rolling deploy max surge fits within capacity planning.
32. Pod restart does not cause distributed leases to double-allocate active slots.
33. Global limiter outage preserves per-pod hard caps.
34. Lease expiry/partition is never treated as KDF termination.
35. Credential version changes while queued -> stale result issues no session.
36. Auth epoch/account status changes during verify -> session denied per policy.
37. Rehash CAS conflict never overwrites password change/reset.
38. New password verifier is verifiable by all nodes before rolling out creation policy.
39. Load test concurrency 1/2/4/8... measures p95/p99, RSS, and CPU.
40. Burst test drains queues and recovers latency once load drops.
41. No OOM/CPU throttling occurs at the approved safe operating point.
42. Queue depth, wait, KDF duration, and in-flight metrics are accurate.
43. Metric labels contain no account/email/IP or PHC.
44. Logs/traces contain no plaintext, normalized passwords, tokens, or verifiers.
45. Rehash storms/cost rollouts never starve legitimate logins.
```

## 32. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using unbounded queues | Backlogs/memory grow, candidate passwords live longer | Bounded queues, max wait, fail fast |
| Limiting only HTTP workers | KDF can still exceed RAM | KDF-specific semaphore/worker cap |
| Sizing concurrency on one pod only | HPA multiplies cluster-wide slots | Account for max replicas and cluster budget |
| Using average memory | Simultaneous peaks cause OOM | Measure peak RSS and reserve headroom |
| Blindly multiplying Argon2id memory by p | Wrong estimate | Understand lane model; measure implementation |
| Comparing scrypt N directly to Argon2id m | Confuses units/costs | Benchmark and use correct formulas |
| Ignoring legacy bcrypt/PBKDF2 | Legacy logins trigger CPU spikes | Budget capacity per algorithm/cost |
| Ignoring failed verifies | Bots exhaust KDF without logging in | Count every KDF operation in budgets |
| Ignoring lazy rehash | Old logins run two KDF operations | Quotas/deferral and benchmarking |
| Running KDF on event loop | Stalls entire server | Bounded worker pool |
| Using unbounded default executor | Internal queue grows unchecked | Bound total submitted futures |
| Releasing semaphore on request cancel | Native KDF keeps running, oversubscribing | Release on actual future completion |
| Using durable brokers for passwords | Secrets persist in backups/DLQs | In-process/ephemeral channels, no persistence |
| Scaling blindly on queue depth | Triggers KDF storms | Max replicas + global budget |
| Treating global lease expiry as job stop | Double-allocates slots | Fencing, renewal, local caps |
| Failing open on Redis limiter errors | Facilitates brute force/DoS | Bounded degraded admission |
| Uncapped reset queue priority | Reset spam starves logins | Proof validation + fair scheduling |
| Caching MATCH to save KDF | Replay/stale authentication | Verify per request; use secure sessions |
| Not rechecking credential version | Stale jobs issue sessions | Version/epoch guards |
| Retrying immediately on 503 | Retry storm | Backoff, jitter, retry budgets |
| Lowering memory cost to fix OOM | Weakens offline guessing resistance | Fix capacity/admission first |
| Bulk-rehashing from old verifiers | Cannot recover passwords | Lazy rehash after MATCH or reset |
| Putting account ID/email in metrics | High cardinality and PII leaks | Aggregate/pseudonymous dimensions |

## 33. Key Takeaways

- **Password KDFs are intentionally expensive workloads.** Queueing and concurrency must be designed as a resource budget, not purely throughput optimization.
- **Budget RAM/CPU before setting worker counts.** For Argon2id, `memory_cost` is in KiB; total KDF memory approximates concurrency × memory cost plus overhead. `parallelism` is not a simple memory multiplier.
- **Scrypt uses `N,r,p`; bcrypt and PBKDF2 primarily increase CPU work.** Benchmark the exact library/cost on real infrastructure.
- **Bounded workers + bounded queues + admission** protect the service. Unbounded queues convert overload into backlogs, latency, and longer candidate-password retention.
- **Never push plaintext passwords into durable queues.** Do not use Base64 or encryption as an excuse to store passwords in brokers/backups/dead-letter queues.
- **HTTP request cancellation does not necessarily stop native KDFs.** Slots must be released only when KDF work actually completes.
- **Local semaphores are not global limits.** HPA, max replicas, rolling deploys, and max surge can multiply total concurrency; enforce per-pod hard caps and cluster budgets.
- **Backpressure is better than accepting every request.** Use 429/503, retry budgets, jitter, and Retry-After per policy; prevent retry storms.
- **Fairness and job priorities require quotas.** Login, reset, dummy verify, hash, rehash, and migration all share the global cap.
- **Queues can make credentials stale.** After MATCH, recheck credential version/auth epoch/account state; lazy rehash must use CAS.
- **Never lower work factors to fix OOM/DoS.** Bound concurrency, admission, capacity, and load shedding first; any KDF policy change requires security review and benchmarking.

### References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, memory/time/parallelism, and memory-hard characteristics.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt, `N,r,p` parameters, and memory estimation.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, salts, and iteration counts.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selecting KDFs, work factors, salts, peppers, and upgrading verifiers.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource limits, throttling, and DoS mitigation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, login flows, and account protection.
- [Python — asyncio](https://docs.python.org/3/library/asyncio-task.html): task cancellation, shield, and coroutine lifecycles.
- [Python — concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html): executors, worker threads/processes, and future completion.
- [Python — threading](https://docs.python.org/3/library/threading.html): semaphores and thread synchronization.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()`, `check_needs_rehash()`, and Argon2 parameters.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): autoscaling replicas and metric behavior.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, shutdown, and drain periods.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): admission control, load shedding, queueing, and overload protection.
- [Little, J. D. C. — A Proof for the Queuing Formula: L = λW](https://doi.org/10.1287/opre.9.3.383): Little's Law for stable queueing systems.
