# Login Burst: Scaling the Login Flow When Many Users Authenticate Simultaneously

## 1. Why Can a Login Burst Exhaust CPU and RAM?

A learning platform opens enrollment for a new term. Tens of thousands of students log in at the top of the hour; many devices automatically retry requests when networks are slow. Every password verification must execute a password KDF such as Argon2id, bcrypt, scrypt, or PBKDF2. If every request passes straight into the verify function without limits, the system can experience sudden spikes in CPU, RAM, and database connections.

With Argon2id or scrypt, each KDF operation can use significant memory. When 100 concurrent requests each require 64 MiB, KDF working memory alone can demand roughly 6.25 GiB, excluding runtime, database client, caches, and OS. If a container is OOM-killed, the entire instance disappears; the autoscaler spins up new instances, keeping the system under sustained pressure.

This is the **login burst** problem: login traffic surges rapidly in a short window while each password verification carries an intentional CPU/RAM cost. Good design must preserve the chosen level of password protection, bound resources, treat users fairly, and reject excess load in a controlled manner.

The lesson **"Login Burst"** belongs to the **Scalability** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module teaches learners how to store and verify passwords securely against offline guessing, distinguish password hashing from general encryption, compare Argon2id/bcrypt/scrypt/PBKDF2, apply salts, tune computational cost, upgrade hashes, and protect the login flow.

After this lesson, you can:

1. Explain why password KDFs impose a different serving capacity limit than ordinary CRUD endpoints.
2. Estimate concurrency from RAM, CPU, and KDF duration, then validate via benchmarks/load tests.
3. Design admission control, semaphores, bounded queues, and load shedding.
4. Combine rate limiting by source, identifier, and global service without creating account enumeration or abusable lockouts.
5. Scale the application tier horizontally while keeping cluster-wide KDF resource bounds.
6. Handle databases, KMS/pepper, MFA, sessions, and rehash-on-login under heavy load.
7. Measure login bursts using synthetic data and detect overload signs before users are impacted.

**Core principle:** preserve the approved KDF profile; regulate concurrent computations, bound queues, and shed load exceeding capacity before the system exhausts resources.

## 2. What Resources Does a Login Request Consume?

Logging in is not just a database query. A request can traverse multiple components:

1. TLS termination, gateway, WAF, and rate limiter.
2. Request parsing, input size validation, and password byte preparation per input policy.
3. Account and credential metadata lookup.
4. Retrieving pepper from a secret service/KMS if the design uses peppering.
5. Verifying the password via KDF.
6. Optionally rehashing the password if the old verifier needs upgrading.
7. Checking account status, risk, MFA, or step-up requirements.
8. Writing audit events and creating session/refresh tokens.

| Component | Resource That Can Bottleneck | Symptoms |
| --- | --- | --- |
| Gateway/rate limiter | CPU, connections, distributed store | 429s rise, pre-app latency rises |
| Account lookup | DB CPU, indexes, connection pool | Query latency and pool wait increase |
| Argon2id/scrypt | RAM and CPU | RSS rises, OOMs, KDF queue lengthens |
| bcrypt/PBKDF2 | CPU and thread scheduling | CPU saturation, request latency rises |
| Pepper/KMS | Network, quota, provider latency | Timeouts, throttling, circuit breakers open |
| Rehash | Extra KDF operation during login | Latency and memory rise on legacy accounts |
| MFA provider | Network, quota, delivery capacity | Challenges slow or fail to send |
| Session/audit store | DB/cache throughput | Login verified but fails to complete |

Do not rely on a single CPU metric to conclude the login tier can accept more requests. For memory-hard KDFs, **RAM and concurrency may become the limit before CPU**.

## 3. Password KDF Is an Intentional Protection Mechanism

Password hashing must make each password guess costly, especially if an attacker obtains the database and guesses offline. The work factor is not a performance bug to strip away; it is part of the chosen protection level.

| Algorithm | Primary Cost | What to Watch During a Burst |
| --- | --- | --- |
| **Argon2id** | Memory, passes, and parallelism (`m`, `t`, `p`) | Peak RSS, memory per operation, CPU time, concurrency |
| **scrypt** | Parameters `N`, `r`, `p` with memory-hard behavior | RAM per profile, allocation failures, CPU, and parallelism |
| **bcrypt** | Logarithmic cost, CPU | CPU saturation, latency per cost, and 72-byte input behavior |
| **PBKDF2** | Iteration count and PRF | CPU time, thread pool, throughput |

Cost numbers from two different algorithms cannot be compared directly. For example, bcrypt cost 12 does not mean "twice as strong" as PBKDF2 with 600,000 iterations. Configurations must be benchmarked on real hardware and runtime, then stored as server-managed profiles.

### 3.1. Do Not Lower Cost to Solve a Login Burst

When the system is overloaded, reducing Argon2id `m/t`, scrypt `N/r/p`, bcrypt cost, or PBKDF2 iterations directly in production weakens offline guessing resistance. If a weaker profile is written, future database dumps will be easier to crack.

Instead, handle bursts by:

- Limiting concurrent KDF operations.
- Rate limiting and admission control.
- Short, bounded queues with deadlines.
- Load shedding and appropriate retry responses.
- Scaling resources after benchmarking and verifying memory headroom.
- Temporarily deferring non-essential rehashing per policy when burst load is high.

Do not change an old hash's cost by editing metadata. Upgrading requires a verified candidate password, a fresh salt, and a new hash operation.

## 4. Estimating Capacity From RAM and CPU

Capacity planning starts with the KDF profile, container/VM limits, baseline memory, and how many operations can run concurrently.

### 4.1. RAM-Based Concurrency Formula

Initial estimate:

~~~text
C_RAM = floor((M_limit - M_baseline - M_reserve) / M_KDF_peak)

M_limit       = actual memory limit of the process/container
M_baseline    = app/runtime/DB pool/cache memory before KDF runs
M_reserve     = headroom for GC, thread stacks, native allocations, telemetry
M_KDF_peak    = measured peak memory of one KDF operation
~~~

This is a **capacity estimate**, not a hard guarantee. Libraries differ in allocation overhead and parallel behavior; benchmark with the exact library, build, CPU architecture, and container limits.

### 4.2. Worked Example

Suppose an instance has:

| Component | Assumed Value |
| --- | ---: |
| Memory limit | 4 GiB |
| App/runtime baseline | 1.5 GiB |
| Reserve | 0.5 GiB |
| Peak memory per Argon2id operation | 64 MiB |

Remaining RAM for KDF is 2 GiB, or 2,048 MiB. The preliminary mathematical bound is 2,048 / 64 = 32 concurrent operations.

Do not automatically set the semaphore to 32. That figure omits peak memory when many operations initialize simultaneously, DB/client buffers, native allocators, and measurement variance. A conservative starting configuration might test 8–12 concurrent operations in staging, then measure peak RSS and latency under mixed load.

### 4.3. CPU Also Limits Concurrency

Memory is not the sole constraint. If each verify uses ~250 ms of CPU and the instance has a fixed CPU quota, too many concurrent KDFs will cause thread contention and drive up p95/p99. With bcrypt/PBKDF2, CPU may be the primary limit; with Argon2id/scrypt, both CPU and RAM matter.

Set `C_safe = min(C_RAM, C_CPU, C_policy)`. `C_CPU` must be measured via load testing; `C_policy` is the maximum concurrency accepted by the service owner. The formula describes concurrency limits only and does not replace benchmarks or SLOs.

### 4.4. Theoretical vs. Actual Throughput

A Little's Law approximation for a stable system is `L = λW`, where `L` is the average number of requests in progress, `λ` is request throughput per second, and `W` is average processing time. If at most 8 KDFs run concurrently and each verify averages 250 ms, theoretical KDF throughput is roughly 8 / 0.25 = 32 operations/second.

This figure is not a commitment of real-world capacity. It ignores DB, KMS, MFA, session time, CPU contention, GC, queueing, and tail latency. Use it to understand the relationship between concurrency and throughput, then measure on a production-like system.

## 5. Queueing: Short Queues Are Better Than Unbounded Queues

When request arrivals exceed concurrency, requests can:

- Wait for a KDF slot.
- Be rejected immediately by admission control.
- Wait in a bounded queue and time out.

An unbounded queue turns a brief burst into thousands of waiting requests, holding connections, memory, and potentially password bytes in RAM longer. When queue wait exceeds client deadlines, timed-out requests may retry, amplifying load further.

### 5.1. Bounded Queue Design

| Property | Recommendation |
| --- | --- |
| Queue capacity | Bounded per instance and service-wide |
| Queue wait deadline | Shorter than the remaining request deadline |
| Admission | Check quotas before admitting a request to the KDF queue |
| Cancellation | Cancel unstarted work if client disconnects/times out, where safely supported by library and runtime |
| Fairness | Prevent one account/IP/tenant from exhausting all slots |
| Metrics | Queue depth, wait duration, rejections, timeouts |
| Failure mode | Controlled rejection; never bypass password verification |

Do not hold a database transaction or connection while a request waits for a KDF slot. Read the credential record in a short query, release the connection, wait for admission and verify; only then perform a brief CAS update if rehashing is needed.

### 5.2. Queue Deadlines and Retries

If queue wait already consumes most of the request timeout, accepting more requests only triggers a retry storm. When the queue nears capacity, reject early with a temporary error or rate limit per policy. If returning `Retry-After`, base the value on serving capacity and avoid returning different values depending on whether the account exists.

Discourage immediate client retry loops. Use exponential backoff with jitter on controlled clients; the server must still enforce rate limits since not all clients obey backoff.

## 6. Admission Control and Semaphores for KDF

Admission control decides which requests may enter expensive computation. Semaphores cap the number of active operations.

### 6.1. Placement of Control Layers

A typical order:

1. Gateway/WAF checks request size, TLS, bot signals, and coarse rate limits.
2. Application validates JSON, password byte length, and identifier format.
3. Rate limits by source/identifier/tenant and global service.
4. Fetches credential metadata using a short, consistent query.
5. Validates profile/cost bounds against the server registry.
6. Requests a slot from the KDF semaphore or bounded queue.
7. Executes the single selected verifier.
8. Only upon verification success considers rehash, MFA, and session issuance.

Never allow clients to select algorithm, cost, pepper key ID, or profile in a login request.

### 6.2. Per-Instance and Cluster-Wide Limits

A local semaphore protects one process. With 20 pods each permitting 16 KDFs, the cluster can run 320 concurrent operations. When the autoscaler adds pods, total concurrency grows again.

Account for:

- **Per-instance cap:** prevents a pod from exceeding its memory/CPU budget.
- **Cluster-wide admission/rate budget:** keeps total load within database, KMS, and backend capacity.
- **Per-tenant fairness:** prevents one large tenant from consuming capacity for other tenants.
- **Global overload behavior:** when the cluster is overloaded, reject early instead of building deeper queues.

A global limiter can use token buckets, leases, or distributed quotas. Evaluate the store's consistency, latency, and failure modes. If the central limiter loses connectivity, do not fall back to "allow all," as that fails open for both resource exhaustion and brute force.

### 6.3. Python Example: Semaphore and Timeout (Illustrative)

The following example illustrates single-process admission only. It is **not a distributed limiter** and excludes rate limiting, databases, MFA, or sessions. KDF libraries may execute native code; in production, choose an appropriate executor/thread model and measure actual memory.

~~~python
import asyncio


class KdfCapacityExceeded(Exception):
    pass


class KdfAdmission:
    def __init__(self, max_in_flight: int, max_wait_seconds: float):
        self._semaphore = asyncio.Semaphore(max_in_flight)
        self._max_wait_seconds = max_wait_seconds

    async def acquire(self):
        try:
            await asyncio.wait_for(
                self._semaphore.acquire(),
                timeout=self._max_wait_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise KdfCapacityExceeded() from exc

    def release(self):
        self._semaphore.release()


async def verify_with_admission(admission, blocking_verify, *args):
    # Cancellation while waiting for a slot prevents KDF from starting.
    await admission.acquire()
    future = None
    try:
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, blocking_verify, *args)
        # Shield prevents request cancellation from cancelling the wrapper
        # while native KDF work is still running.
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        # A native KDF generally cannot be force-cancelled safely.
        # Keep the semaphore slot occupied until that work really finishes.
        if future is not None:
            while not future.done():
                try:
                    await asyncio.shield(future)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            try:
                future.exception()  # Consume a late exception after cancellation.
            except BaseException:
                pass
        raise
    finally:
        admission.release()
~~~

Notes:

- `asyncio.Semaphore` limits only within one process; multiple worker processes each have separate semaphores.
- The semaphore does not bound coroutines waiting for a slot. Add an admission cap or bounded queue upfront so waiters are also bounded.
- `run_in_executor(None, ...)` uses the default executor; configure worker counts and memory headroom compatible with the semaphore.
- The timeout only bounds waiting for a slot. It does not automatically abort an already-started native KDF.
- Never catch a capacity exception and fall back to calling verify via an unbounded path.
- If the client disconnects after KDF begins, the native operation may run to completion; the example keeps the slot occupied until the future completes so the concurrency cap is not violated.

### 6.4. Separating the KDF Pool From the General Thread Pool

If KDFs occupy all workers in a shared executor, lightweight tasks like health checks, DB callbacks, or session handling can be starved. A dedicated pool enables isolated limits and observability, though total memory/CPU across all pools must still be budgeted.

Health checks should meaningfully reflect serviceability without running an expensive KDF every few seconds. Use lightweight liveness and readiness based on queue saturation, dependencies, and overload state; avoid adding load while the system is stressed.

## 7. Rate Limiting: Protecting Both Resources and Users

Rate limiting does not replace password KDFs. It bounds online attempts and reduces the ability of a single client to monopolize KDF capacity.

### 7.1. Multiple Limit Dimensions

| Dimension | Purpose | Considerations |
| --- | --- | --- |
| IP/network prefix | Block high-volume sources | NAT/proxies may group many users; avoid broad hard blocks |
| Account identifier | Reduce targeted guessing against an account | Ensure responses do not reveal account existence |
| IP + account pair | Curb targeted attempts | Can be bypassed by distributing across IPs |
| Device/session/risk signal | Detect anomalous behavior | Signals can be spoofed; not authoritative identity |
| Tenant/organization | Share capacity fairly | May require tiered quotas per contract |
| Global service | Protect total CPU/RAM/KMS/DB | Requires load shedding past threshold |

### 7.2. Avoiding Abusable Lockouts

If the system locks an account for an hour after 5 wrong passwords, an attacker can deliberately submit 5 wrong requests to lock out someone else's account. Instead of relying purely on hard lockouts:

- Use progressive delays and multi-dimensional rate limits.
- Apply step-up/MFA or risk challenges where appropriate.
- Send security notifications via verified channels when suspicious activity is detected.
- Never reveal exact thresholds or lock status of another account to attackers.
- Provide recovery paths for affected legitimate users.

Rate limits must be fair and observable. Never use raw email addresses as metric labels or expose them in public errors.

### 7.3. Conceptual Token Bucket

A token bucket allows a bounded short burst, then refills at a configured rate. For example, an account with bucket capacity 5 and refill rate 1 token per 30 seconds can submit up to 5 requests initially, then recover gradually. This is purely an **algorithmic example**, not a recommended universal configuration.

In distributed deployments, avoid giving each pod an independent bucket without a global cap: 20 pods could multiply allowed attempts by 20x. Consider key partitioning, distributed counters, leases, or a quota service with appropriate availability.

## 8. Mitigating Account Enumeration Under High Load

Systems typically have branches for non-existent accounts and existing accounts with wrong passwords. If the first returns immediately while the second runs Argon2id, an attacker can measure timing.

### 8.1. Dummy Verification Carries Real Cost

Some systems run verify against a valid dummy hash when the account does not exist. The dummy branch **must always fail** and never issue a session.

However, dummy KDFs consume CPU/RAM. If an attacker sends thousands of random identifiers, dummy verification itself becomes a DoS vector. Therefore:

1. Rate limiting and admission control must run before dummy KDF.
2. Use one or a few pre-generated dummy verifiers under an audited profile; do not generate per request.
3. Bound concurrency/queueing and track dummy operations in a separate metric bucket.
4. Evaluate timing under real load; legacy costs may differ from the dummy profile.
5. Do not claim the entire endpoint is constant-time solely because dummy verify is present.

### 8.2. Keep Public Responses Consistent

Status codes and bodies for non-existent accounts and wrong passwords should avoid noticeable differences. When overloaded, return temporary errors or rate limits per policy, but avoid returning `429` for real accounts while non-existent accounts always receive `401` in a way that creates an oracle.

Internal logs should still distinguish `account_not_found`, `password_mismatch`, `kdf_capacity_exceeded`, and `rate_limited` using controlled event codes. Never log passwords or full verifiers.

## 9. Database and Consistency During a Login Burst

KDF is usually the most expensive step, yet the database can still become a bottleneck.

### 9.1. Short Queries; Do Not Hold Connections While Waiting for KDF

Recommended flow:

1. Query account ID and credential metadata by index.
2. Read verifier/profile/version.
3. Release the DB connection.
4. Wait for KDF admission and verify.
5. If rehash is needed, execute a brief CAS update against the read credential version/revision.
6. Verify credential state is still valid before issuing a session.

Never keep a transaction open for the entire duration of Argon2id/scrypt execution. Long transactions hold connections, locks, or snapshots, exhausting the DB pool during bursts.

### 9.2. Reading Credentials From Replicas Can Cause Stale Authentication

Replica lag can cause a request to read an old password hash immediately after a user resets their password. If the request verifies the old password against a replica and issues a session, it may accept a revoked credential.

Options:

- Read credentials from the primary or a source with sufficient consistency for authentication.
- Use a monotonic credential epoch/version checked against a non-rollback/non-stale source.
- Before issuing a session, check that the version is still active rather than trusting only the initial snapshot.
- Design sessions so authorization middleware can reject stale versions.

Do not assume all replica reads are safe for credential data. Consistency of password changes/resets is part of authentication security.

### 9.3. Indexes and Connection Pools

- Index login identifiers normalized per system rules.
- Use a primary/unique key on account credentials to retrieve a single record cleanly.
- Never index full password verifiers to "look up passwords."
- Cap DB pools based on maximum instance counts; avoid multiplying oversized default pools during autoscale.
- Monitor pool wait, query latency, lock contention, and replica lag.
- Audit/telemetry should have separate queues/retention; never let logging stall the verify path.

## 10. Pepper/KMS Is a Dependency With Its Own Capacity

If the design uses a pepper, logins may need to call a KMS/secret service or use keys loaded into memory per policy. During a login burst, KMS quota/latency can bottleneck even if app CPU has headroom.

### 10.1. Design Considerations

- Verify key versions and service permissions before rollout.
- Understand KMS quotas, latency, retry policies, and rate limits.
- Avoid simultaneous retries without jitter on provider timeouts.
- Use circuit breakers with clear states and never fail open by omitting the pepper.
- If caching secrets in memory is permitted, define TTL, access permissions, rotation, memory dump risk, and revocation.
- Never place peppers in databases, config repos, logs, or metrics.

### 10.2. Never Arbitrarily Cache Password Verification Results

Caching `password_verified=true` by username can allow others to reuse the result without proving password possession, or preserve validity after a password reset. If pre-auth state exists, it must be a short-lived random challenge/session token bound to the specific browser/session, account, auth stage, and version; never use a shared cache keyed solely by account ID.

Pepper secret caching and **caching authentication verification results** are two different decisions. The former is secret management; the latter is authentication proof management and carries replay risks.

## 11. Rehash-on-Login During a Burst

A login request hitting a legacy hash may need to:

1. Verify using the old KDF.
2. Generate a new hash using the target profile.
3. CAS update the database.

Thus one login can run two KDF operations. If thousands of legacy accounts log in simultaneously after months of inactivity, a rehash wave can double load.

### 11.1. Priority Policy

- Prioritize **accurate verification** and completing authentication per policy.
- Rehash only if the legacy profile needs upgrading, the target profile is approved, and KDF budget is available.
- If budget is insufficient, you may skip rehashing this time per policy and handle it on a subsequent login; never store plaintext passwords in a queue.
- Never lower cost just to rehash faster.
- Rehash only from the newly verified candidate password, using a fresh salt and CAS against the old hash/version.
- If CAS conflicts due to a password reset/change, do not overwrite; check the secret version before issuing a session.

### 11.2. Do Not Push Plaintext Passwords Into Background Queues

A queue storing `password_to_rehash` can persist across memory, disk, brokers, dead-letter queues, traces, and retry logs. That extends the lifetime and copy count of plaintext passwords.

If rehashing cannot run inline during the request, **skipping this time** is usually safer and simpler; the user can be upgraded on the next login. Any deferred-rehash architecture must have a dedicated threat model proving secret handling rather than treating queues as secure storage by default.

### 11.3. Rehash Does Not Change When the User Chose Their Password

Rehash increments `hash_revision`/`hash_updated_at` without changing `password_changed_at` or `password_secret_version` when the underlying secret did not change. Separating these versions prevents session/revocation logic and audits from mistaking verifier maintenance for a password change.

## 12. Horizontal Scaling and Autoscaling

The application tier can scale horizontally because request handling is largely stateless, yet each instance must still enforce its own KDF cap and the cluster must enforce global admission.

### 12.1. Autoscaling Is Only Part of the Solution

CPU- or queue-depth-based autoscalers take time to spin up instances, pull images, warm runtimes, and connect to dependencies. A login burst can peak before new pods are ready.

If each pod has a semaphore of 8 and the autoscaler scales from 5 to 20 pods, total KDF concurrency jumps from 40 to 160. If the DB/KMS does not scale accordingly, the bottleneck simply shifts to another dependency.

Design needs:

- Per-pod memory/CPU and KDF concurrency limits.
- Global quota or admission budget sized to total capacity.
- Scaling signals based on queue wait, KDF in-flight, rejections, CPU/RAM, and dependency latency.
- Warm capacity or scheduled pre-scaling for known login events.
- Immediate load shedding during bursts rather than waiting for the autoscaler to rescue the system.
- DB pools and KMS quotas sized for maximum instance count.

### 12.2. Scaling on Both CPU and Memory

Low CPU utilization does not mean more Argon2id work can be accepted if RAM is near limit. Low memory utilization does not mean PBKDF2 can increase concurrency if CPU quota is saturated.

Minimum observability:

| Metric | Decision Supported |
| --- | --- |
| CPU utilization/throttling | Is CPU contended or quota-throttled? |
| Container RSS/working set | Is there memory headroom left for KDF? |
| KDF in-flight | How many operations are executing? |
| KDF queue depth/wait | How long are users waiting? |
| Admission rejections | How many requests are rejected for capacity? |
| p95/p99 login latency | Is tail latency breaching SLO? |
| DB pool wait/replica lag | Is the database bottlenecking or serving stale reads? |
| KMS latency/throttle | Is the pepper dependency overloaded? |

Do not scale solely on requests/second, because login requests may hit different KDF profiles with different costs.

### 12.3. Avoiding Autoscaling Feedback Loops

As queues grow, the autoscaler adds pods; each new pod opens more KDF slots; DB/KMS overloads; logins slow down; queues grow further. Scaling solely on queue depth can create an amplifying loop.

Enforce a **global cap** on KDF and DB/KMS admission. Autoscale capacity only when dependencies have headroom; if dependencies are saturated, shed load rather than endlessly adding pods.

## 13. Fairness Between Users and Tenants

During a login burst, a single tenant with thousands of devices or a bot can consume slots needed by others. A single global FIFO queue allows one traffic source to monopolize capacity.

### 13.1. Fair Scheduling

Budgets can be partitioned by:

- Tenant/organization.
- Account bucket (without necessarily hard-locking accounts).
- Source/network bucket.
- Request class: login, password reset verification, MFA challenge.
- Priority/SLO per published policy.

Never prioritize users simply because an account exists prior to verification; that can create an enumeration oracle. Apply quotas by tenant/source or non-sensitive risk classes.

### 13.2. Preventing Starvation

If one tenant floods requests, other tenants' queues must not wait indefinitely. Weighted fair queueing or separate token buckets can help, provided state and cardinality are bounded. For smaller systems, per-source buckets plus a global cap may be simpler than a complex scheduler.

### 13.3. Never Lock Accounts Just to Protect Capacity

Permanent account lockouts are easily abused by attackers. Use time-bounded rate limits, progressive delays, challenges/MFA, and recovery; keep public messages consistent. Never let one source lock out large numbers of accounts via wrong passwords.

## 14. Load Shedding and Degraded Mode

When capacity is exceeded, controlled rejection is better than letting every request wait until timeout and bringing down the whole service.

### 14.1. Request Classification

| Request | Behavior Under Overload |
| --- | --- |
| Password login | Admission per KDF budget; reject early if no slot |
| Password reset request | Separate limits; prevent unbounded email/SMS sending |
| Password reset token verify | Protect KDF/DB and rate limit tokens per policy |
| MFA challenge | Dedicated quota/provider capacity; never bypass MFA |
| Rehash-on-login | Can skip/defer this time if permitted by policy |
| Health check | Lightweight; never run an expensive KDF per probe |
| Admin recovery | High-privilege flow with separate controls and auditing |

### 14.2. Degraded Mode Must Not Weaken Authentication

In degraded mode:

- Never skip password verification.
- Never omit pepper when KMS errors.
- Never skip MFA/step-up.
- Never accept unknown or malformed hashes.
- Never issue sessions just because queues are full.
- Optionally defer rehashing, auxiliary telemetry, or non-essential tasks per policy.
- Return temporary or rate-limit responses with retry guidance.

If the database or KMS cannot properly verify, the system must reject authentication in a controlled manner. Availability must never be bought by accepting unverified credentials.

## 15. Error Responses and Client Retries During a Login Burst

Overload messages should inform clients they can retry later without revealing account status.

Example response:

~~~json
{
  "code": "AUTH_TEMPORARILY_UNAVAILABLE",
  "message": "Login service is busy. Please try again later.",
  "request_id": "req_8e14b2c17d3a4f98"
}
~~~

Some endpoints may use HTTP 429 for policy rate limits; infrastructure dependency failures may use 503. Stay consistent with your API contract and avoid turning status codes or bodies into an account-existence oracle.

Client retries:

- Use exponential backoff and jitter.
- Respect `Retry-After` if sent.
- Stop retrying if the user closes the page or cancels login.
- Never store passwords in local storage/analytics for background retries.
- Never retry credential mismatch errors as if they were transient failures.

The server must still control repeated requests because clients are untrusted and may ignore backoff.

## 16. Load Testing: Simulating Login Bursts With Synthetic Data

Do not benchmark with real user accounts/passwords or export production hashes to load-testing tools. Generate synthetic datasets with dummy KDF profiles and passwords.

### 16.1. Scenarios to Measure

| Scenario | Objective |
| --- | --- |
| Warm steady state | Baseline throughput and p95/p99 |
| Sudden burst | Sharp jump from low load to peak |
| Ramp-up | Identify where queueing/rejections begin |
| Sustained peak | Verify ability to hold load over time |
| Mixed KDF profiles | Argon2id, bcrypt, scrypt, legacy PBKDF2 |
| Rehash wave | Many legacy accounts logging in together |
| Wrong-password traffic | Measure verify cost and response contract |
| Unknown-account traffic | Measure dummy verify and enumeration behavior |
| KMS latency/failure | Evaluate pepper dependency |
| DB slowdown/replica lag | Evaluate connection pool and stale credential risk |
| Pod restart/autoscale | Verify cold start and total concurrency |
| Retry storm | Verify client/server backoff and admission |

### 16.2. Metrics to Collect

- Request rates, successes/failures/429/503 in aggregate buckets.
- KDF duration p50/p95/p99 by profile bucket.
- KDF in-flight, queue depth, queue wait, and rejections.
- CPU utilization/throttling and memory peak/RSS/OOM.
- DB query latency, connection pool wait, and replica lag.
- KMS latency, throttling, timeouts, and circuit breaker state.
- Rehash attempted/succeeded/skipped/CAS conflicts.
- MFA completion and session issuance rates.
- Client retry rate and request cancellations.

Never use emails, usernames, passwords, verifiers, tokens, or raw request IDs as metric labels. Use only low-cardinality labels such as algorithm family/profile bucket, result class, app version, and approved region.

### 16.3. Finding the Knee Point

Increase load in steps and watch for the point where:

- Throughput stops increasing while latency keeps rising.
- Queue wait starts climbing rapidly.
- CPU throttling or RSS approaches limits.
- Rejections/OOMs appear.
- DB/KMS latency rises even before the KDF tier saturates.

This is where the system hits its limit. Set operating capacity below the knee point with enough headroom for bursts, deploys, and dependency incidents. Never treat peak throughput from a single run as daily operating capacity.

### 16.4. Checking Against SLOs

A hypothetical SLO example:

| Metric | Illustrative Target |
| --- | --- |
| Login p95 at normal load | Under 1 second |
| Login p99 during supported burst | Under 2 seconds |
| KDF admission rejection at target load | Near 0 |
| OOM kills | 0 |
| Queue wait | Within request deadline |
| KMS availability | Per dependency SLO |

These numbers only illustrate how SLOs are set; they are not standard thresholds for every Argon2id profile or infrastructure. Real SLOs must align with user experience, threat model, KDF cost, and capacity.

### 16.5. Admission and Burst-Handling Flow

~~~mermaid
flowchart TD
    A["Login request"] --> B["Validate input and edge rate limit"]
    B --> C{"Global/tenant quota remaining?"}
    C -->|No| R["Load shed: 429/503 per policy"]
    C -->|Yes| D["Read credential metadata via short query"]
    D --> E["Validate scheme and cost bounds"]
    E --> F{"KDF slot ready within deadline?"}
    F -->|No| R
    F -->|Yes| G["Verify password with historical KDF"]
    G --> H{"Password valid?"}
    H -->|No| I["Public invalid credentials; internal audit reason"]
    H -->|Yes| J["Check account state, MFA, and secret version"]
    J --> K{"Eligible?"}
    K -->|No| L["Restricted flow; no full session"]
    K -->|Yes| M["Rehash if needed and budget permits"]
    M --> N["CAS update if rehashed"]
    N --> O["Issue session per policy"]
~~~

The diagram shows a conceptual flow. In practice, global quota may sit before or after account lookup depending on the threat model; the invariants are **never running expensive KDFs without admission**, never holding DB connections while waiting, and never skipping verification under overload.

### 16.6. Login Burst Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| LB-01 | Steady-state login load | p95/p99 within SLO |
| LB-02 | Sudden burst several times baseline | Queue and concurrency never exceed cap |
| LB-03 | Sustained peak over long duration | No OOM or steadily growing memory leak |
| LB-04 | Highest approved Argon2id memory cost | Peak RSS stays within headroom |
| LB-05 | Legacy scrypt profile | Memory cap and semaphore take effect |
| LB-06 | High bcrypt cost in allowlist | CPU saturation measured and controlled |
| LB-07 | Historical PBKDF2 iterations | Thread pool not occupied unboundedly |
| LB-08 | Multiple worker processes per pod | Total concurrency stays within pod budget |
| LB-09 | Multiple pods running | Global admission preserves total capacity |
| LB-10 | Autoscaler doubles instances | DB/KMS pools/quotas not over-multiplied |
| LB-11 | Queue reaches capacity | New requests rejected in a controlled way |
| LB-12 | Queue wait exceeds deadline | Timeouts/rejections do not trigger retry storm |
| LB-13 | Client disconnects before slot acquired | KDF does not start |
| LB-14 | Client disconnects after native KDF starts | Slot remains held until KDF finishes |
| LB-15 | KDF executor saturated | Lightweight health checks still respond |
| LB-16 | Non-existent account | Response does not reveal account via body/status |
| LB-17 | Dummy verify under burst | Quota-bounded and causes no OOM |
| LB-18 | Per-IP rate limit behind NAT | Does not broadly lock out legitimate users |
| LB-19 | Per-account identifier rate limit | Does not create an account enumeration oracle |
| LB-20 | One tenant sends most traffic | Other tenants retain capacity per fairness policy |
| LB-21 | Bot sends wrong passwords continuously | Cannot occupy all KDF slots |
| LB-22 | Rehash wave of legacy accounts | Rehash quota does not starve verifications |
| LB-23 | Rehash budget exhausted | Login follows policy; no plaintext queued |
| LB-24 | Password reset occurs during rehash | CAS does not overwrite new verifier |
| LB-25 | Replica lag after password reset | Old credential cannot be used to issue session |
| LB-26 | KMS throttle/timeout | Circuit breaker/bounded retries, pepper not dropped |
| LB-27 | DB pool runs out of connections | KDF does not hold connections while waiting; load sheds properly |
| LB-28 | Synchronized client retries | Backoff/jitter and server admission keep load stable |
| LB-29 | Pod restart mid-burst | Does not cause amplifying retry/restart loop |
| LB-30 | Metrics under heavy load | No email, username, password, verifier, or token in labels |
| LB-31 | Login response during overload | Status/body does not create account enumeration |
| LB-32 | KDF profile metadata outside allowlist | Rejected before running KDF |
| LB-33 | Right password but MFA incomplete | Full session not issued |
| LB-34 | Global limiter unavailable | Does not fail-open for all requests |
| LB-35 | Autoscaler reaches max replicas | Load shedding still protects dependencies |
| LB-36 | Burst ends and queue drains | Latency recovers, no lingering unbounded backlog |

Run the matrix using **synthetic accounts/passwords** in staging or a performance test environment. Set load and time limits; never use production hashes/passwords or run brute-force tests against real user data.

## 17. Hypothetical Capacity Planning Example

Suppose a cluster has 10 instances. Each instance has a KDF semaphore of 8, peak KDF memory of 64 MiB, and mean verify time of 250 ms in synthetic benchmarks.

| Quantity | Assumed Value |
| --- | ---: |
| Instances | 10 |
| KDF concurrency/instance | 8 |
| Theoretical total concurrency | 80 |
| Theoretical concurrent KDF memory | 5 GiB |
| Mean verify duration | 0.25 seconds |
| Theoretical throughput by KDF slots | 320 verifies/second |

Do not treat 320 verifies/second as production capacity. Subtract headroom, account lookup, KMS, rehash, MFA, DB pool, GC, and tail latency. If each instance can only safely run 5 KDFs after benchmarking, the cluster has 50 slots; if the global admission cap permits only 40, **40 is the admitted limit**, not 80.

### 17.1. Rehash Waves Alter Capacity

If 20% of logins require verifying a legacy hash and computing a new rehash, average KDF operations per login exceed 1. With one verify and one sequential hash, KDF processing time for that subset can nearly double in comparable cases; actual impact depends on old/new profiles and resource overlap.

Monitor the rehash rate and assign a separate quota. Prioritize verification and skip rehashing this time when capacity is tight, if policy permits. Never put passwords into a background queue to catch up later.

### 17.2. Do Not Multiply Concurrency When Scaling Pods Without Checking Dependencies

Scaling from 10 to 20 instances may double KDF slots, yet if each instance holds a 30-connection DB pool, total connections jump from 300 to 600. KMS quotas or DB max connections may be breached before KDF reaches capacity.

Capacity planning must cover the entire path, not just the Argon2id function.

## 18. Case Study: Class Start Time Overloads the Login Tier

A learning platform has 60,000 students starting class at 08:00. Within the first 2 minutes, many devices log in simultaneously and some clients retry over slow mobile networks.

Initial system:

- 8 application instances.
- Each instance runs an unbounded number of async KDF tasks.
- Argon2id profile has a 64 MiB memory cost.
- DB pool of 40 connections per instance.
- No global admission control.
- Autoscaler looks only at CPU.

Symptoms:

1. RSS climbs rapidly and several containers get OOM-killed.
2. Pod restarts drop in-flight requests; client retries add more load.
3. DB pool wait increases because requests hold connections while waiting for KDF.
4. Autoscaler adds pods; total DB connections exceed database limits.
5. Login p99 spikes; the reset flow also slows down.

### 18.1. Root Cause Analysis

- KDF memory was not bounded per instance.
- No bounded queue or admission control existed.
- Autoscaler added pods without global caps for KDF/DB.
- DB transactions/connections were held during KDF execution.
- Client retries lacked backoff/jitter.
- No separation existed between rehash budgets and verify capacity.

### 18.2. Remediation Plan

**Step 1 — Protect instances:** benchmark peak memory, add a per-instance semaphore, bounded queue, and deadline; never change Argon2id cost to reduce load.

**Step 2 — Protect the cluster:** add global admission/token budget, tenant/source quotas, and DB connection budgets sized for max pod count.

**Step 3 — Shorten DB occupancy:** read credentials in a brief query and release the connection before KDF; run CAS updates after verification in a short transaction.

**Step 4 — Handle bursts:** rate limits, load shedding, retry-after, and backoff with jitter; run dummy verifies only after admission.

**Step 5 — Rehash:** separate quota; skip rehash during high bursts if policy permits; never queue plaintext passwords.

**Step 6 — Autoscaling:** scale on queue wait, KDF in-flight, CPU/RAM, and dependency headroom; pre-scale before class starts.

**Step 7 — Verify:** synthetic load tests for sudden burst, sustained peak, KMS slowdown, DB lag, pod restarts, and rollbacks.

### 18.3. Discussion Questions

1. Why can 100 Argon2id requests cause OOM even if each individual request runs fine?
2. When does RAM limit concurrency before CPU?
3. Why is a local semaphore insufficient with multiple pods?
4. Why can an unbounded queue turn a burst into a retry storm?
5. Why shouldn't a DB connection be held while waiting for a KDF slot?
6. When does dummy verify help prevent enumeration, and why does it also create DoS cost?
7. How can rehash-on-login double KDF work?
8. Why shouldn't plaintext passwords be sent to a background queue for rehashing?
9. How can replica lag allow an old password to be accepted after a reset?
10. Why is CPU-only autoscaling insufficient for Argon2id/scrypt?

## 19. Login Burst Deployment Checklist

- [ ] Argon2id/bcrypt/scrypt/PBKDF2 profiles approved and benchmarked on real hardware/runtime.
- [ ] Work factor is never lowered during bursts to increase throughput.
- [ ] Peak memory/CPU measured per profile, including native allocations and runtime overhead.
- [ ] Per-instance KDF concurrency cap and global admission budget in place.
- [ ] Queue has bounds, deadlines, and fairness; no DB transactions/connections held while waiting.
- [ ] Load shedding triggers before CPU/RAM/DB/KMS resources are exhausted.
- [ ] Rate limits by source, identifier, tenant, and global service designed to avoid lockouts/enumeration.
- [ ] Dummy verify has a quota, is not generated per request, and does not run before admission control.
- [ ] Clients cannot select algorithm, cost, input policy, or pepper key ID.
- [ ] DB credential queries use indexes; pools sized for maximum instance count.
- [ ] Credential reads have appropriate consistency; sessions never rely on stale secret versions.
- [ ] KMS/pepper quotas, timeouts, retry jitter, and circuit breakers tested; no fail-open.
- [ ] Rehash has a quota; skippable per policy during high bursts; no plaintext stored in queues.
- [ ] CAS/transactions protect rehash from concurrent password changes/resets.
- [ ] Autoscaling accounts for CPU, memory, queues, KDF in-flight, and dependency headroom.
- [ ] Client retries use exponential backoff/jitter and never retry wrong passwords.
- [ ] Metrics have low cardinality and exclude passwords, verifiers, emails, tokens, or request IDs.
- [ ] Load tests use synthetic accounts/passwords and multiple KDF profiles.
- [ ] Tests cover sudden bursts, sustained peaks, retry storms, KMS/DB degradation, and pod restarts.
- [ ] SLOs, knee point, operating headroom, runbooks, and rollback procedures established.

**Key takeaway:** a login burst is a capacity problem for the **entire authentication flow**, where password KDFs impose intentional CPU/RAM cost. Scale safely by benchmarking approved profiles, bounding concurrency, bounded queues, admission control, rate limiting, fairness, and load shedding; horizontal scaling requires global caps so overload is not pushed onto databases or KMS. Run rehashes only within budget, never retain plaintext passwords in queues, and never overwrite newer credentials. When safe verification is no longer possible, reject in a controlled way rather than dropping KDF, pepper, or MFA.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, and work factors.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication, rate limiting, account enumeration, and reauthentication.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — resource limits and DoS prevention.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — detecting and mitigating credential stuffing.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id and memory/time/parallelism parameters.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt and memory cost.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- Python, [asyncio synchronization primitives](https://docs.python.org/3/library/asyncio-sync.html) — semaphores and concurrency limits within an event loop.
- Python, [asyncio task and executor APIs](https://docs.python.org/3/library/asyncio-eventloop.html#executing-code-in-thread-or-process-pools) — offloading blocking tasks from the event loop.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — overload, queueing, retries, and cascading failures.
- Google SRE, [Handling Overload](https://sre.google/sre-book/handling-overload/) — admission control, load shedding, and capacity.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting passwords and authentication flows.
