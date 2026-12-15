# Worker Limits

**Worker limits** are how you control the number of password verification or hash generation operations allowed to run concurrently, the number of requests allowed to wait, the CPU/RAM allocated to KDFs, and how the system responds when capacity is full. In an authentication service, a single call to **Argon2id, bcrypt, scrypt, or PBKDF2** can consume significant resources. If every request spawns its own thread/task and invokes a KDF unboundedly, a legitimate login surge or an attack can exhaust RAM, saturate CPU, spike system-wide latency, and block users from logging in.

This lesson belongs to the **Scalability** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module teaches storing and verifying passwords securely against offline guessing threats, distinguishing one-way password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, using per-password salts, tuning computational cost, upgrading hashes, and protecting the login flow. In this context, a **worker** is an execution unit that can take on a KDF task; it may be a thread, process, pooled task, or slot granted by a dedicated service. The label matters less than having **enforceable resource bounds**.

> **Principle:** KDFs must run within a bounded CPU/RAM budget; queues must be finite; admission control must happen **before KDF**; and under overload, the system must reject or defer in a controlled way. Never spawn a worker per request, never let queues grow unboundedly, and never automatically lower password hash cost to save an overloaded node.

## 1. Why Do Password KDFs Need Worker Limits?

A login request can trigger:

1. Reading the password record and checking metadata;
2. Applying the proper text profile/encoding;
3. Running the KDF to verify the candidate;
4. Optionally generating a new hash for rehash-on-login;
5. Checking MFA/sessions and persisting state.

Of these, the KDF is typically the most CPU/RAM-intensive step. An attacker does not need the right password: they can send many wrong passwords to force the server to run KDFs continuously. If the system accepts infinite requests without bounding workers, CPU and RAM are spent on computations that yield zero value for legitimate users.

```mermaid
flowchart TD
    A["Login requests"] --> B["Cheap validation + rate limit"]
    B --> C["Bounded KDF admission"]
    C -->|Slot available| D["Finite worker pool"]
    D --> E["Argon2id / bcrypt / scrypt / PBKDF2"]
    E --> F["Verify result"]
    C -->|Queue full / no slot| G["Reject or controlled retry"]
    F --> H["MFA / session policy"]
```

### Consequences of Having No Limits

| Issue | Progression | Impact |
| --- | --- | --- |
| RAM exhaustion | Many Argon2id/scrypt operations allocate memory together | OOM kills, restart loops, impacts other requests |
| CPU saturation | Many bcrypt/PBKDF2 or parallel KDF operations | Login p95/p99 spikes, other APIs slow down |
| Queue growth | Requests arrive faster than workers finish | Queue memory grows, widespread timeouts |
| Thread explosion | Each request creates a new thread | Scheduler/context-switch and memory overhead |
| Retry storm | Clients retry on timeouts/503s | Load surges right when the system is weakest |
| Cross-tenant starvation | One tenant occupies all KDF slots | Other users cannot log in |
| Autoscaling amplification | Bad traffic triggers cluster scale-out | Costs rise and attack surface widens |

**Password KDFs are intentionally expensive** to make offline guessing costly. That same property requires the server to bound concurrent computations. The goal is picking a cost strong enough for password storage while setting **concurrency matched to real capacity**.

## 2. What Is a Worker in the Authentication Flow?

Workers can be implemented in several ways:

- **Thread pool:** a fixed number of threads pulling tasks from a queue.
- **Process pool:** separate processes that can isolate runtime/memory better depending on platform.
- **Async semaphore:** bounds how many coroutines may enter the KDF section simultaneously; synchronous KDFs still require an appropriate thread/process executor to avoid blocking the event loop.
- **Dedicated KDF service:** the auth service sends requests to a separate service with independent admission control and resource budgets.
- **Container/pod workers:** processes/slots inside each replica configured per CPU/RAM limits.

A worker currently executing a KDF can be thought of as **a busy slot**. A request waiting for a slot is not an active worker. The system must bound separately:

1. Concurrent executing KDFs;
2. Queued requests;
3. Maximum time spent waiting in the queue;
4. Total request lifetime;
5. Request volume from a given source/account/tenant.

### Do Not Confuse Thread Count With KDF Slots

If a thread pool has 32 threads but a semaphore allows only 4 KDFs to run, at most 4 KDFs execute concurrently through that gate. Conversely, if 4 worker processes each spawn multiple internal threads/parallel KDF lanes, actual execution threads can exceed expectations.

**A limit is only effective if every KDF call path goes through it.** If the login route uses a semaphore while password reset, signup, change-password, MFA recovery, or background rehash call the KDF directly, total load can still breach the budget.

## 3. How Each Algorithm's Cost Affects Workers

Algorithms have different resource profiles. You cannot pick the same worker count for every KDF merely because each request is called "one verify."

| KDF | Primary Resource | Key Parameters | Implications for Worker Pool |
| --- | --- | --- | --- |
| **Argon2id** | RAM and CPU; memory-hard | memory cost (KiB), time cost, parallelism | Each task can occupy tens of MiB or more; concurrency is RAM-bound first |
| **scrypt** | RAM and CPU; memory-hard | N, r, p, dkLen | Memory depends on N/r; guard metadata and total RAM |
| **bcrypt** | CPU | cost/rounds, prefix, input handling | Not memory-hard like Argon2id; high cost keeps workers busy longer |
| **PBKDF2-HMAC** | CPU | PRF, iterations, dkLen | High iterations prolong CPU time; high concurrency saturates cores |

### Rough Argon2id Estimate

If Argon2id memory cost is `65536 KiB`, that equals roughly **64 MiB per KDF operation** in library memory cost units. With 8 concurrent operations:

\[
8 \times 64\ \mathrm{MiB} = 512\ \mathrm{MiB}.
\]

This is only the primary memory region requested by the KDF; it **excludes** heap, runtime, thread stacks, HTTP buffers, DB pools, allocator overhead, background tasks, and the OS. Therefore, a pod with a 1 GiB RAM limit should not blindly permit 8 concurrent Argon2id operations.

### Rough scrypt Estimate

A common formula to estimate scrypt's primary memory region is:

\[
M \approx 128 \times N \times r\ \text{bytes}.
\]

For example, `N=2^{15}, r=8`:

\[
128 \times 32768 \times 8 = 33{,}554{,}432\ \text{bytes}
\approx 32\ \mathrm{MiB}.
\]

This figure estimates the main memory block, excluding overhead and implementation details. `p` can increase total work and affect resources depending on library implementation. Check the specific API and enforce memory limits.

### bcrypt and PBKDF2

With bcrypt, raising cost increases CPU time sharply (roughly exponentially with cost). With PBKDF2, raising iterations scales HMAC computations roughly linearly. Both can tie up CPU longer at high concurrency. Never conclude "bcrypt uses little RAM so worker count is infinite"—every thread/process still carries overhead and CPU remains finite.

**Numerical examples only illustrate budgeting math**, not default production settings. Costs must be benchmarked on real hardware and deployment environments.

### Salts Are Not Worker IDs

When **creating a new password hash**, the library or application must generate a unique salt using a **CSPRNG** (cryptographically secure pseudorandom number generator), matching the KDF's length and format. Never derive salts from worker ID, pod name, timestamp, username, or a shared environment variable. When verifying, use the salt stored in the encoded record; never generate a fresh salt to check a password. Two workers hashing the same password must normally produce two different salts and two different encoded hashes—that is correct behavior, not config drift.

## 4. Calculate RAM Budgets Before Choosing Concurrency

For memory-hard KDFs, deriving worker limits from RAM budgets is critical.

A conservative planning formula:

\[
C_{\text{RAM}} =
\left\lfloor
\frac{R_{\text{pod}} - R_{\text{base}} - R_{\text{reserve}}}
{M_{\text{KDF}}}
\right\rfloor
\]

Where:

- `R_pod`: actual memory limit of the container/pod;
- `R_base`: baseline RAM usage at high load without KDFs running;
- `R_reserve`: buffer for spikes, allocator, runtime, and other processes;
- `M_KDF`: estimated RAM budget for one KDF operation;
- `C_RAM`: maximum concurrent KDF operations by RAM.

Illustrative example:

| Component | Assumed Value |
| --- | ---: |
| Pod memory limit | 1024 MiB |
| Runtime + app + DB pool under high load | 280 MiB |
| Reserve for spikes/overhead | 168 MiB |
| Argon2id memory cost | 64 MiB |
| Remaining RAM for KDF | 576 MiB |
| Theoretical RAM-derived limit | 9 operations |

You do not have to configure 9 slots. Choosing 6 or fewer provides a safety margin and lets you measure actual behavior. If the allocator or library shows higher peak memory than assumed, lower actual slots.

### Budget Totals Instead of Looking Only at KDF

Containers also handle HTTP, TLS, serialization, database connections, logging, and background tasks. A KDF worker holds input/output and stack while memory-hard allocations are active. **Never allocate all remaining RAM to KDFs.**

### Never Mechanically Divide Memory Limits

Memory cost in a PHC or record is metadata stored by older records. If a record has a higher cost than current policy, the verifier must still check guards and process according to allowed profiles. Never let anomalous records force allocations past limits just because division yielded a valid worker count.

## 5. Calculating CPU Budgets and Parallelism

RAM is not the only limit. bcrypt and PBKDF2 primarily consume CPU; Argon2id and scrypt also require substantial CPU. A service may have enough RAM for 20 tasks yet only enough CPU to serve 5 tasks within acceptable latency.

A rough estimate:

\[
C_{\text{CPU}} \le
\frac{N_{\text{core}} \times U_{\text{budget}}}
{K_{\text{CPU per job}}}
\]

Where:

- `N_core` is usable CPU cores per cgroup/container limit;
- `U_budget` is the CPU fraction reserved for KDF after leaving budget for HTTP/runtime/DB;
- `K_CPU per job` is average CPU consumed by one KDF while running, measured under the exact library configuration.

This is a **planning model**, not an exact formula for every scheduler. CPUs time-slice, a single KDF can use multiple threads, and latency is impacted by memory bandwidth and cache contention.

### Argon2id Parallelism Is Not Application Worker Count

Argon2id's `p` parameter controls parallelism inside a single KDF operation. It is **different** from the number of KDF operations the application runs concurrently.

Example:

```text
Application KDF slots = 4
Argon2id parallelism p = 2

At most 4 concurrent verify operations.
Each operation may use up to 2 internal lanes/workers depending on implementation.
Total runnable execution threads can exceed 4.
```

Do not mechanically multiply `4 × 2 = 8 CPU cores` in every case, yet account for internal parallelism when benchmarking. If each KDF spawns an internal thread pool while the app also runs a large thread pool, oversubscription can increase CPU context switching and degrade latency.

### Balancing RAM, CPU, and Latency

Concurrency limits should satisfy all constraints simultaneously:

\[
C_{\text{KDF}} \le \min(C_{\text{RAM}}, C_{\text{CPU}}, C_{\text{operational}})
\]

`C_operational` is the operational cap based on SLOs, load tolerance, actual workers, and headroom for other endpoints. Determine the final value via **benchmarking and load testing**, not formulas alone.

## 6. Queues Must Be Finite

When all KDF slots are busy, new requests may wait in a queue. A finite queue gives the system a **clear stopping point**.

| Design | Behavior | Consequence |
| --- | --- | --- |
| Unbounded queue | Accepts every request, waits its turn | Memory grows, requests expire before running, retry storms |
| Finite queue + timeout | Accepts only a bounded waiting count | Fails fast under overload, protects workers |
| No queue, try-acquire | Runs only if a slot is free immediately | Predictable latency; requires sensible client retries |
| Large queue with no deadline | Old requests still run after clients give up | KDF wastes resources needlessly |

**Queue length is part of the budget**, not merely a performance knob. Each queued item can hold request context, identifiers, connection state, callbacks, and buffers. Large queues also stretch wait times before KDF starts.

### Simple Wait-Time Formula

With `C` workers and each KDF averaging `T` seconds, approximate theoretical throughput is:

\[
\lambda_{\text{service}} \approx \frac{C}{T}
\]

With 4 workers and each KDF taking 0.4 seconds:

\[
\lambda_{\text{service}} \approx \frac{4}{0.4}=10
\text{ ops/second}.
\]

This is an ideal estimate assuming independent tasks and zero contention; actual throughput can be lower when memory bandwidth or CPU is contended. If requests arrive steadily at 20 ops/second, the queue grows continuously because arrival rate exceeds service rate.

### Queues Do Not Replace Admission Control

If a queue holds 1,000 requests while KDF slots only process 10 ops/second, the last request waits nearly 100 seconds. Many login requests whose deadlines already expired will still execute afterward. **Rejecting early** is usually far better than accepting excessive work that cannot finish in time.

## 7. Pre-KDF Admission Control

Admission control decides whether a request is allowed to consume KDF resources. It should run after cheap checks, before invoking heavy KDFs.

### Reference Processing Order

1. Bound body size, parse request, and validate basic format;
2. Check rate limits by source/identifier/tenant per policy;
3. Look up credential record and verify account state per consistency contract;
4. Validate scheme, salt, tag, cost, text profile, and record size;
5. Check deadline/request cancellation;
6. Grant a KDF slot or bounded queue slot;
7. Execute the single verifier;
8. Return result or handle rehash within a separate budget.

**Never run KDF before checking cost metadata.** An Argon2id record with huge `m`, scrypt with abnormal `N/r`, or PBKDF2 with massive iterations can cause a DoS from a single request.

### Admission Control Diagram

```mermaid
flowchart TD
    A["HTTP request"] --> B["Body / encoding limits"]
    B --> C["Rate limit + account policy"]
    C --> D["Load and validate password record"]
    D --> E{"Scheme and cost allowed?"}
    E -->|No| F["Fail closed / recovery"]
    E -->|Yes| G{"KDF slot available?"}
    G -->|Yes| H["Run KDF"]
    G -->|No| I{"Bounded queue has room?"}
    I -->|Yes| J["Wait within deadline"]
    I -->|No| K["429 / 503 controlled rejection"]
    J --> H
    H --> L["Verify result"]
```

### Admission Control Must Cover Every Endpoint on the Same Path

Routes that can accidentally bypass limiters:

- Password login;
- Signup/account registration;
- Password change;
- Password reset completion;
- Post-login rehash;
- Admin credential reset;
- Import/migration or background batches.

**Total KDF load is the sum across all routes**, not just the login endpoint. All must pass through a shared resource budget or intentionally partitioned pools.

## 8. Bounded Worker Pool Pseudocode

The example below illustrates **bounding KDF tasks and queueing**. It is Python async-style pseudocode; thread/process executor usage must be adapted to your library and runtime.

```python
import asyncio


class KdfBusy(Exception):
    pass


class BoundedKdfGate:
    def __init__(self, max_inflight: int, max_waiting: int):
        self.slots = asyncio.Semaphore(max_inflight)
        self.max_inflight = max_inflight
        self.max_waiting = max_waiting
        self.waiting = 0
        self.lock = asyncio.Lock()

    async def run(self, operation, *, wait_timeout: float):
        # Illustrates bounding requests waiting for admission.
        async with self.lock:
            if self.slots.locked() and self.waiting >= self.max_waiting:
                raise KdfBusy()
            self.waiting += 1

        acquired = False
        try:
            await asyncio.wait_for(
                self.slots.acquire(), timeout=wait_timeout
            )
            acquired = True
        except asyncio.TimeoutError:
            raise KdfBusy()
        finally:
            async with self.lock:
                self.waiting -= 1

        try:
            # operation must execute inside an appropriate executor/process pool.
            return await operation()
        finally:
            if acquired:
                self.slots.release()
```

**Limitations of the pseudocode:** this illustrates a semaphore and bounded waiting counter, not a production queue implementation. `asyncio.Semaphore.locked()` is not an atomic try-acquire; races can occur between checking and acquiring, and tasks awaiting the semaphore are still created in the event loop. In production, use a **bounded queue + fixed workers** or an atomic try-acquire/admission primitive; never spawn unbounded tasks just to wait on a semaphore.

### Fixed Worker Queue Pattern

```python
# PSEUDOCODE: queue with maxsize and fixed workers.
queue = asyncio.Queue(maxsize=MAX_WAITING)


async def submit_kdf(job, deadline):
    if deadline <= monotonic():
        raise RequestExpired()
    try:
        queue.put_nowait(job)
    except asyncio.QueueFull:
        raise KdfBusy()
    return await wait_for_job_result(job, deadline=deadline)


async def kdf_worker():
    while service_is_running():
        job = await queue.get()
        try:
            if job.cancelled or job.deadline <= monotonic():
                job.complete_as_expired()
                continue
            result = await run_in_dedicated_executor(job.operation)
            job.complete(result)
        except Exception as exc:
            job.complete_as_error(classify_kdf_error(exc))
        finally:
            queue.task_done()
```

`monotonic`, `wait_for_job_result`, `run_in_dedicated_executor`, and `job` are hypothetical abstractions. Ensure exceptions are never swallowed into login success, job results never place plaintext into logs, and workers have a shutdown/drain policy.

### Never Block the Event Loop

Calling a synchronous KDF directly inside an async request handler can block the entire event loop during computation. This stalls health checks, cancellations, network I/O, and lightweight requests. Offload KDFs to a **bounded thread/process executor** or a dedicated service, and bound how many jobs are submitted to the executor.

## 9. Thread Pools, Process Pools, and KDF Services

| Model | Pros | Risks / Things to Measure |
| --- | --- | --- |
| Fixed thread pool | Low spawn overhead, smooth native library integration | Thread stacks, GIL/runtime semantics, internal native threads, shared memory, thread safety |
| Fixed process pool | Process isolation, per-process resource caps | IPC, data copying, worker restarts, per-process RAM baseline |
| Dedicated KDF worker deployment | Independent scaling and cgroups, isolates load from API | Network hop, protecting requests, queues, and service-to-service auth |
| Managed KDF service | Offloads capacity/policy management | Vendor dependency, latency, sensitive data crossing another boundary |

There is no single best model for every language. Check **whether the KDF library uses native code, thread safety, cancellation semantics, memory allocation, and how the runtime schedules workers**.

### Beware of Nested Parallelism

An app with 8 worker processes, each allowing 4 concurrent KDFs, where each Argon2id uses `p=2`, can produce far more runnable threads and memory regions than "8 processes" suggests at first glance. Benchmark inside a container with production-like cgroup CPU/RAM limits.

### Isolate KDFs From Other Workers

Never share a single unbounded thread pool for:

- Memory-hard KDFs;
- Sending reset emails;
- Outbound HTTP;
- Thumbnail/image processing;
- Database queries;
- Telemetry export.

If KDFs fill a shared pool, lightweight jobs like health checks or notifications can starve. Use dedicated pools or quotas and assign sensible priorities.

## 10. Backpressure and Responses Under Overload

When no KDF slots remain or the queue is full, the service must respond clearly so clients know not to retry continuously.

| Situation | Possible Response | Meaning |
| --- | --- | --- |
| Per-account/IP rate limit exceeded | HTTP 429 | Request rate exceeds policy |
| KDF pool/queue temporarily full | HTTP 503 + appropriate `Retry-After` | Service is overloaded |
| Invalid/unsupported credential record | Generic auth failure or recovery path | Does not leak algorithm/account state |
| KDF internal error/OOM guard | Appropriate service error, no session issued | Technical error, fail closed |
| Request deadline expired before admission | 503/429 per API contract | Avoids running jobs past usefulness |

**Never return overly detailed errors** such as "this account has Argon2id m=262144 so the server ran out of RAM" or "username does not exist." Internal telemetry may record reason classes; external responses must curb account enumeration.

### Retries Must Be Bounded

- Include `Retry-After` where appropriate;
- Clients use exponential backoff and jitter;
- Never retry wrong passwords;
- Never automatically fire parallel requests for the same login attempt;
- Use idempotency keys only for operations with idempotent semantics; never make login/refresh tokens replayable at will.

A client retrying faster than the server drains will grow queues and prolong outages. **Backpressure must propagate from the KDF pool out to gateways/clients**, not stay trapped inside workers.

## 11. Fairness: One Tenant Must Not Monopolize All KDF Slots

If every tenant shares one FIFO queue, one high-volume customer can take nearly every slot/queue spot. For multi-tenant services, evaluate quotas and fairness.

### Allocation Dimensions

- By tenant/customer;
- By account identifier;
- By source IP/network or risk bucket;
- By task type: login, reset, signup, admin action, rehash;
- By priority/SLO tier.

Do not rely on a single simple key. IP rate limits suffer from NAT/shared networks; username limits let attackers drain a victim's quota; tenant limits must prevent cross-tenant impact.

### Priority Queue Classes

A design can separate:

| Class | Example | Policy |
| --- | --- | --- |
| Interactive authentication | Login, password step before MFA | Clear latency SLO, fair quotas |
| Credential recovery | Completing password reset after verification | Protected against starvation, still rate-limited |
| New credential creation | Signup/password change | Can use dedicated pool/quota |
| Opportunistic rehash | Upgrading hash after valid login | Skippable or deferrable under overload |
| Bulk migration | Controlled internal tasks | Background execution, low quota, batch caps |

**Never let bulk rehash compete equally with interactive logins** during peak hours. Rehash is a storage upgrade; if slots are tight, keep the valid old hash and upgrade on a future login per policy.

### Fairness Must Not Weaken Authentication

If one tenant has records with higher cost, never silently switch them to a lower cost just to match another tenant's quota. Fairness regulates **execution turns and resources**, not password protection strength.

## 12. Timeouts and Cancellation: An Expired Request Does Not Mean the KDF Stopped

A common mistake is configuring an HTTP timeout and assuming the KDF stops as well. In many native libraries, once a KDF starts, cancelling the coroutine or closing the client connection **does not reliably stop the running computation**.

Example:

```text
Client sends login
  -> KDF worker starts Argon2id
  -> Client times out after 2s and closes connection
  -> Server cancels HTTP task
  -> Native KDF keeps running to completion
```

If every client times out and retries, the server continues running the old request's KDF alongside the new one. This is **work amplification**.

### Three Timeouts to Distinguish

| Deadline | Meaning | On Expiration |
| --- | --- | --- |
| Admission wait timeout | Time waiting for a slot/queue | Do not admit new KDF job |
| Request deadline | Total allowed request lifetime | Do not issue session if request is no longer valid |
| KDF execution duration | Actual time KDF runs | Native computation may not be interruptible mid-flight |

### How to Handle It

- Before enqueueing, verify enough time remains in the deadline;
- If the job has not started and the client cancels, mark cancelled and remove from queue;
- Once KDF starts, hold the slot until computation actually ends or the process stops safely;
- If KDF finishes after the request was cancelled, discard the result and create no session;
- Never release the semaphore immediately when the HTTP coroutine cancels if native KDF is still running, or actual KDFs will exceed the limit;
- Base timeouts on p95/p99 benchmarks and queue budgets rather than picking arbitrarily short values.

**Never write candidate passwords into durable job queues or logs.** In-memory queues should hold minimal data with TTL/deadlines and never serialize plaintext to disk. If using a dedicated service, channels need TLS/mTLS and payloads must not persist past active processing.

## 13. Autoscaling: Adding Replicas Increases Total KDF Slots

One pod having 4 KDF slots does not mean the whole system has 4. If the autoscaler scales to 10 pods, total concurrent KDFs approach 40 (excluding internal pools).

\[
C_{\text{cluster}} \approx
N_{\text{replica}} \times C_{\text{per replica}}
\]

Example:

| Pods | KDF Slots/Pod | Approximate Total Slots |
| ---: | ---: | ---: |
| 2 | 4 | 8 |
| 5 | 4 | 20 |
| 10 | 4 | 40 |
| 20 | 4 | 80 |

Autoscaling helps handle legitimate login bursts, but if traffic is bot-driven, the system can **inflate infrastructure spend just to serve more bad KDF requests**. Each pod still needs local caps; the cluster needs proper quotas/rate controls.

### Local Bounds vs. Global Bounds

| Mechanism | What It Protects | Limitations |
| --- | --- | --- |
| KDF slots per pod | Prevents one pod from breaching local RAM/CPU | Total concurrency scales with replica count |
| Distributed rate limit | Curbs attempts by account/IP/tenant service-wide | Does not directly measure per-KDF RAM |
| Global admission quota | Caps total admitted work | Requires reliable quota store and partition handling |
| Autoscaling max replicas | Caps total capacity/cost | Does not stop a single pod from flooding or filling local queues |
| Gateway concurrency limit | Blocks requests before auth service | Must cover all entry points |

### Do Not Rely Solely on a Distributed Semaphore

A Redis/lease-based global semaphore can suffer issues:

- Node loses connectivity while KDF keeps running; lease expires and slot is re-issued;
- Consumer crashes without releasing slot;
- Misconfigured TTL/clock/renewal causes over-admission or stuck slots;
- Redis failover leaves slot state ambiguous;
- One lease covers multiple KDFs if app lifecycle tracking is flawed.

If using global admission, give tokens/leases clear semantics and keep local hard caps. **Local memory/CPU safety must never depend solely on a distributed lock.**

### Queue-Based Autoscaling Needs Guardrails

Growing queue depth can signal scale-out, but combine it with:

- Rate-limit-passed request rate;
- KDF service time and CPU/RAM;
- Queue timeout/rejection rates;
- Maximum replica count and cloud budget;
- Anomalous traffic indicators;
- Ability of database/session store/KMS to scale alongside.

Never scale indefinitely just because the queue grows. At max replicas, backpressure must take over.

## 14. Rate Limiting vs. Worker Limiting

These two layers complement rather than replace each other.

| Rate Limiting | Worker Limiting |
| --- | --- |
| Caps request count over a time window | Caps KDFs executing at a given instant |
| Protects by IP, account, tenant, device/risk | Protects service CPU/RAM and latency |
| Mitigates online brute force / password spraying | Stops admitted requests from exhausting resources simultaneously |
| Usually placed at gateway/auth layer | Placed right before KDF executor/worker |
| May use token buckets/sliding windows | Uses bounded queues/semaphores/worker pools |

An attacker can spread requests across many IPs to bypass per-IP limiters yet still fill the KDF pool. Conversely, legitimate requests arriving in a tight burst can fill the worker pool without violating per-minute rate limits.

### Recommended Ordering

1. Gateway: request size, connection limits, global abuse controls;
2. Auth service: rate limits by account/IP/tenant and risk signals;
3. Credential layer: record/cost validation;
4. KDF admission: bounded slots/queue;
5. KDF execution;
6. Session/MFA policy.

**Never rate limit only after KDF completes.** By then, the expensive resources have already been spent.

### Unknown Accounts and Dummy KDF

Some systems run a dummy KDF when a username does not exist to narrow timing differences. Dummy KDFs still consume worker slots and CPU/RAM. Therefore:

- Dummy verifiers must share the same pool/admission/rate limits as real verifiers;
- Never run multiple dummy KDFs or test every scheme;
- Pick an appropriate cost and measure impact under non-existent-account traffic;
- Prevent attackers from sending random identifiers to force infinite KDF work;
- External responses should curb account enumeration without trading away worker budgets.

## 15. Record Costs Must Be Validated Before Assigning a Worker

KDF parameters normally live inside encoded hashes or metadata records. The verifier must validate them **before placing jobs into the pool**.

| KDF | Pre-KDF Checks |
| --- | --- |
| Argon2id | PHC scheme/version, `m/t/p`, salt/tag lengths, record length, RAM and time bounds |
| bcrypt | Valid prefix/variant, cost in range, encoded hash length, input byte behavior (72-byte legacy) |
| scrypt | `N/r/p/dkLen` valid types and on allowlist, salt/tag size, memory estimate, maxmem |
| PBKDF2 | PRF allowlist, min/max iterations, dkLen, salt/tag size, and encoding |

**Never accept cost from the client request.** Clients send only the candidate password; scheme/cost/profile must come from server-managed, validated password records. Database records still need guards because bad imports, corruption, or DB-tampering attackers could alter metadata.

### Do Not Let Parsers Allocate Before Guarding

Some libraries parse PHC/encoded strings inside their verify function and may allocate resources from metadata. To block out-of-bounds costs before KDF, use a controlled parser/adapter or an API that inspects metadata first. Check library version and actual semantics; never assume every verifier enforces application cost policies.

### Distinguishing Mismatches From Technical Errors

- **Mismatch:** candidate password did not match a valid record; apply failed-attempt/risk policy.
- **Invalid record:** invalid schema/prefix/cost/salt/tag; fail closed, audit reason class.
- **Resource limit:** record exceeds approved KDF ceiling; do not run and never fall back to fast algorithms.
- **Infrastructure error:** worker pool, KMS, or library error; never issue session, handle availability separately.

Never catch a generic exception, treat it as a wrong password, and try another KDF. A technical error is not a signal to run more algorithms.

## 16. Rehash and Batch Migration Need Separate Budgets

After verifying a valid password, the system may upgrade a legacy record to the current policy. Yet rehashing adds another KDF operation:

```text
Login request:
  verify old hash (1 KDF)
  if match and needs upgrade:
      create current hash (1 KDF)
  => can cost 2 KDFs in one login
```

If every successful login rehashes immediately, a large traffic wave can nearly double KDF operations. Account for **verify + create** in worker budgets.

### Allocation Approach

- Share the admission budget while enforcing quotas by KDF operation type;
- Prioritize interactive verifies so logins are not blocked;
- Opportunistic rehashes can be skipped when the pool is busy and done on a subsequent login;
- Batch migrations run at low rate, with pause/resume and task caps;
- Never store plaintext passwords to run batch rehashes later;
- Never hash an old encoded hash in place of the candidate password.

### Decision Examples

| Situation | Action |
| --- | --- |
| Pool has spare slots, password just verified, valid legacy record | May rehash immediately |
| Pool nearly full, login near SLO threshold | Defer rehash; continue MFA/session per policy |
| Legacy bcrypt record with ambiguous 72-byte semantics | Do not rehash blindly; may require a new password |
| Record cost exceeds guard | Fail closed/recovery; never run KDF past ceiling |
| Off-peak bulk migration | Dedicated background pool, low quota, stop switch |

### CAS Remains Required When Workers Rehash

Rehash can race with password resets/changes. After generating the new hash, update via compare-and-swap against the old record version/hash. On CAS conflict, discard the new output; never overwrite a password reset and never retry infinitely.

## 17. Worker Configuration and Safe Startup

Worker limits should be managed as versioned security/operational configuration, not arbitrary per-pod numbers.

Conceptual YAML example:

```yaml
password_kdf:
  policy_id: argon2id-v4
  current_creation:
    algorithm: argon2id
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1

  execution:
    max_inflight_per_instance: 4
    max_waiting_per_instance: 12
    admission_wait_ms: 150
    request_deadline_ms: 2500
    worker_shutdown_grace_ms: 5000

  limits:
    max_password_bytes: 1024
    max_encoded_record_bytes: 4096
    reject_cost_outside_allowlist: true
    allow_fallback_to_fast_hash: false

  background:
    rehash_enabled: true
    rehash_max_inflight: 1
```

**Numbers are illustrative only**, not universal production recommendations. Benchmark under real CPU/RAM limits and review legacy records. Do not force identical `max_inflight` across hardware classes with different capacities; however, all classes must enforce the same security policy for allowed hash creation schemes/costs.

### Startup Validation

On service startup, check:

1. Worker count, queue size, and timeouts are positive integers within approved ranges;
2. Estimated total RAM for KDF slots leaves headroom;
3. CPU limit suffices for chosen parallelism;
4. Executor/worker pool is instantiated finitely, never per request;
5. All supported verifier profiles and cost guards are configured;
6. Background rehash has its own quota;
7. Readiness turns true only once pools, dependencies, and policy snapshots are valid.

If config is missing or out of bounds, fail startup/readiness per policy rather than silently setting a huge worker count or dropping limits.

## 18. Graceful Shutdown and Multi-Replica Deploys

When a pod is terminated during a rolling deployment, running KDF jobs may not yet be finished. Shut down cleanly:

1. Stop accepting new jobs;
2. Set readiness to false so load balancers stop sending requests;
3. Drop expired/unstarted jobs per policy;
4. Drain active workers within the grace period;
5. Never issue sessions for cancelled or invalidated requests;
6. If forced to stop, treat unfinished jobs as failures and let clients retry with backoff;
7. Never write candidate passwords/job payloads to disk to recover queues.

### Do Not Let Rolling Deploys Double Workers Past Budget

During deployment, Kubernetes may spin up new pods before old pods terminate. If both carry full KDF slots, total concurrency can temporarily overshoot targets. Account for:

- `maxSurge` and `maxUnavailable`;
- max replicas under autoscaling;
- terminating pods still draining KDFs;
- node CPU/RAM quotas;
- shared database, Redis, and KMS capacity.

If the cluster has an aggregate KDF budget, size for **peak deployment capacity**, not just desired replica count.

### Policy Rollouts Must Never Lower Cost

Worker count can vary with capacity; password creation cost must follow the current approved policy. When old and new nodes coexist during a deploy, old nodes must never rehash newer records down to lower cost. Use transition allowlists, policy versions, and CAS.

## 19. Benchmarking and Selecting Practical Worker Counts

Never choose worker counts solely from a developer laptop. KDF performance depends on CPU model, RAM bandwidth, cgroups, container runtime, native libraries, parallelism, and competing workloads.

### Minimum Benchmark

Measure every supported scheme/profile:

- Right and wrong verify duration;
- New hash duration;
- CPU time and utilization;
- Process/container RSS/peak memory;
- Throughput at 1, 2, 4, 8... concurrent KDFs;
- p50/p95/p99 latency;
- Queue wait and timeouts/rejections;
- OOMs, throttling, and context switching;
- Impact on lightweight endpoints, health checks, DB pools, and MFA.

### Illustrative Sample Results Table

| KDF / Concurrency | p50 Verify | p95 Verify | Peak RAM | CPU Utilization |
| --- | ---: | ---: | ---: | ---: |
| Argon2id, 1 | 180 ms | 210 ms | 90 MiB | 25% |
| Argon2id, 2 | 190 ms | 250 ms | 165 MiB | 48% |
| Argon2id, 4 | 230 ms | 410 ms | 315 MiB | 88% |
| Argon2id, 8 | 470 ms | 900 ms | 610 MiB | 100% |

These figures are **completely hypothetical to illustrate trends**, not hardware measurements or cost recommendations. As concurrency rises, throughput can climb until saturation, after which p95/p99 latency degrades rapidly. Pick a point with headroom, not the peak-throughput point if it leaves the service unable to absorb bursts.

### Test Under Mixed Load

Do not benchmark KDFs in an empty process. Run simultaneously:

- HTTP request parsing and TLS;
- DB lookups/session writes;
- Rate limiters;
- MFA challenges;
- Logging/metrics;
- Signup/reset/rehash;
- Health checks and background tasks.

Ensure KDFs do not exhaust shared worker pools or impair service health/management.

## 20. Worker Pool Metrics and Alerts

Metrics must distinguish **running, waiting, rejected, and completed tasks**.

| Illustrative Metric | Meaning | Alert Condition |
| --- | --- | --- |
| `kdf_inflight{scheme,operation}` | Running KDF operations | Continuously near ceiling |
| `kdf_queue_depth{class}` | Waiting jobs | Rising steadily / hitting max |
| `kdf_queue_wait_seconds` | Time waiting for admission | p95/p99 exceeds budget |
| `kdf_duration_seconds{scheme,operation}` | KDF duration | Spikes after release/cost change |
| `kdf_rejected_total{reason}` | Requests rejected before KDF | Spike may indicate flood or insufficient capacity |
| `kdf_timeout_total{stage}` | Timeouts at admission/request/execution | Distinguish stages |
| `kdf_worker_restart_total` | Worker/process restarts | Crashes/OOMs/native errors |
| `kdf_memory_bytes{instance}` | RSS/peak memory | Approaching container limit |
| `kdf_cpu_throttled_seconds` | CPU throttling | Latency rising due to quota |
| `kdf_rehash_skipped_total{reason}` | Deferred rehashes | Migration backlog growing |
| `kdf_policy_reject_total{scheme,reason}` | Disallowed record cost/format | Bad import/corruption/attack |

### Never Attach Sensitive Data to Metric Labels

Never use passwords, usernames, emails, session IDs, raw hashes, salts, peppers, or tokens as labels. Cardinality explodes and sensitive data can linger in monitoring systems. Use scheme, operation, release, region, capacity class, and reason class.

### Alerts Should Drive Concrete Actions

- Queue full/rejections rising: check traffic, rate limiter, capacity, and autoscaling max;
- RSS near limit: lower KDF concurrency safely, inspect memory estimates/record costs;
- CPU throttling rising: check cgroup limits, parallelism, and contention;
- KDF latency rising post-release: compare libraries, cost policy, node class;
- Background rehash competing with logins: throttle or pause batching;
- Worker restarts/OOMs: keep fail-closed, investigate crashes/allocators;
- One scheme showing anomalous duration: check cost metadata and record distribution.

## 21. Practical Scenario: Login Burst OOMs a Pod

**Hypothetical scenario:** an auth service runs in pods with a 1 GiB memory limit; Argon2id uses 64 MiB memory cost. Developers set a 32-worker thread pool because the host has many CPUs; the default queue is unbounded. Every login request spawns a task and waits on a semaphore while still holding request context. The gateway times out after 2 seconds and clients auto-retry.

When a bot sends a login burst:

1. 32 Argon2id operations start and consume most RAM;
2. Hundreds of other tasks wait on the semaphore, holding memory/connections;
3. Gateway times out and clients retry, generating more requests;
4. Pod gets OOM-killed and Kubernetes restarts it;
5. Surviving pods take extra traffic and overload too;
6. Autoscaler adds replicas, inflating costs while loading database/Redis/KMS;
7. Some health checks starve, making cluster recovery difficult.

### Analysis

| Symptom | Root Cause |
| --- | --- |
| OOM despite each KDF using only 64 MiB | 32 concurrent runs plus overhead and app baseline |
| Too many waiting tasks | Semaphore lacked a bounded queue |
| KDF continues after client timeout | Native computation is not cancelled with the HTTP task |
| Retries amplify load | No backoff/jitter or clear overload response |
| Autoscaling multiplies total slots | No global admission / replica ceiling |
| Health checks slow down | Shared executor/pool or CPU/RAM exhaustion |

### Remediation Plan

**Step 1 — Enforce local hard caps:** calculate RAM/CPU budgets, lower KDF slots/pod per benchmark; leave headroom for runtime and other traffic.

**Step 2 — Bounded queue:** use fixed workers, a queue with maxsize and deadline; reject early when full instead of spawning unbounded tasks.

**Step 3 — Pre-KDF admission:** check request size, rate limits, record cost guards, and deadlines before claiming a slot.

**Step 4 — Backpressure:** return appropriate 429/503, `Retry-After`, client exponential backoff/jitter; never retry wrong logins or send parallel retries.

**Step 5 — Isolate workloads:** give rehash/batch migration a separate background quota pauseable when interactive logins surge.

**Step 6 — Bound autoscaling:** set max replicas/global budget; monitor total slots and dependency capacity.

**Step 7 — Test cancellation/shutdown:** verify slots release only when KDF actually finishes; cancelled requests issue no sessions.

### Discussion Questions

1. Why does having 32 threads not mean a pod has enough RAM for 32 Argon2id operations?
2. What impact does an unbounded queue have even when a semaphore already limits running KDFs?
3. Why doesn't a client timeout prove a native KDF stopped?
4. How does autoscaling from 2 to 10 pods change total KDF slots?
5. Should rehashes receive the same priority as interactive logins? Why or why not?
6. Which metrics distinguish memory exhaustion, CPU saturation, and queue overload?

## 22. Checklist and Self-Check Questions

### Worker Limits Checklist

- [ ] Do all Argon2id/bcrypt/scrypt/PBKDF2 call paths pass through **bounded KDF admission**?
- [ ] Are in-flight KDFs bounded by **RAM, CPU, parallelism, and SLO**?
- [ ] Is peak memory calculated for Argon2id/scrypt alongside runtime/allocator/HTTP/DB overhead?
- [ ] Is Argon2id `p` accounted for separately from application KDF worker count?
- [ ] Are thread/process/executor pools finite, never spawned per request?
- [ ] Are async handlers prevented from running synchronous KDFs directly on the event loop?
- [ ] Does the queue enforce `maxsize`, deadline, and admission timeout?
- [ ] Are requests that expired/cancelled before execution removed from the queue?
- [ ] If native KDF cannot be cancelled, is the slot held until computation truly finishes?
- [ ] Do per-IP/account/tenant rate limits run before KDF while worker limits still protect resources?
- [ ] Are record scheme/cost/size validated before invoking the verifier?
- [ ] Do unknown/invalid schemes or out-of-bounds costs fail closed without falling back to fast hashes?
- [ ] Do queue/worker fairness controls stop one tenant or batch rehash from monopolizing capacity?
- [ ] Are rehash verify + create counted as two KDFs with their own quota?
- [ ] Can background migration be paused/throttled without storing plaintext for batch rehash?
- [ ] Are local slots, global quotas, autoscaling max replicas, and peak rollout capacity calculated?
- [ ] Do clients receive proper 429/503 responses and use bounded retry backoff/jitter?
- [ ] Does worker shutdown drain cleanly without issuing sessions for cancelled jobs?
- [ ] Do benchmarks capture p50/p95/p99, CPU/RAM, concurrency, queue wait, and OOM/throttling?
- [ ] Do metrics exclude passwords, usernames, raw hashes, salts, peppers, and tokens?
- [ ] Are mixed load, floods, full queues, KMS/Redis/DB outages, cancellation, and rolling deploys tested?

### Self-Check Questions

1. Why do password KDFs need worker limits even when rate limiting is enabled?
2. How do Argon2id and scrypt create RAM pressure as concurrency rises?
3. How does Argon2id `p` differ from application worker count?
4. What components must be subtracted in the RAM-based KDF worker estimation formula?
5. Why can an unbounded queue still cause outages when in-flight KDFs are already bounded?
6. When arrival rate exceeds service rate, how does the queue behave?
7. Should admission control run before or after KDF? Why?
8. Why shouldn't you spawn unbounded tasks and let them all wait on a semaphore?
9. What are the memory/IPC/isolation trade-offs between thread pools and process pools?
10. When a client times out, why might a native KDF continue running?
11. If a slot is released when the coroutine cancels while the native KDF has not stopped, does the worker limit still hold?
12. How does autoscaling replica counts change total KDF concurrency?
13. What different goals do per-pod worker limits and cluster-wide rate limits protect?
14. Why can one tenant starve another in a FIFO queue?
15. Should bulk rehash run at the same priority as interactive logins?
16. Why can rehash on login require two KDF operations?
17. At what step must Argon2id/scrypt/PBKDF2 cost metadata be validated?
18. Why must password hash cost never be lowered when a pod is overloaded?
19. Which metrics indicate queue overload rather than CPU saturation?
20. When a queue is full, why is 503/429 with backpressure better than accepting infinite requests?

**Key takeaway:** worker limits are part of password hashing protection. **Argon2id/scrypt** require RAM and CPU budgets; **bcrypt/PBKDF2** can still saturate CPU under high concurrency. Use finite workers/executors, finite queues, pre-KDF admission control, deadlines, and backpressure; account for verifies, rehashes, signups/resets, batch jobs, and all replicas/autoscaling. Under overload, reject cleanly or defer rehash—**never lower cost or fall back to fast hashes**. Benchmark on real environments, monitor p95/p99/RAM/CPU/queues, and test cancellation, shutdown, fairness, floods, and multi-region failover to keep authentication secure and available.
