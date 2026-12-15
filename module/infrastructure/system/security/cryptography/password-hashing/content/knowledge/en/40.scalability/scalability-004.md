# DoS via Password Hashing: Controlling KDF Resources While Preserving Authentication Policy

> **Chapter:** Scalability
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understanding how to store and verify passwords securely against offline guessing threats, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, PBKDF2; practicing salts, tuning computational cost, upgrading hashes, and protecting the login flow.
>
> **Objectives:** Understand why password hashing can become a Denial of Service (DoS) surface; estimate CPU/RAM by KDF and concurrency; design rate limits, admission control, semaphores, and finite queues; protect login, signup, reset, and rehash; handle dummy verification, multi-tenancy, autoscaling, and failover; build metrics, load tests, chaos tests, and runbooks without downgrading password hash strength.

## 1. Why Can Password Hashing Be Abused to Cause DoS?

Password hashing is designed to be **intentionally time- and resource-intensive**. When a hash database is stolen, every password guess must pay the KDF cost. With Argon2id or scrypt, the cost also uses substantial memory to make parallel scaling on attacker hardware expensive.

This property also creates an online attack surface: if the login endpoint lets unauthenticated requests trigger unbounded KDF operations, an attacker can submit many wrong passwords and force the server to do expensive work.

A simple scenario:

1. The attacker sends thousands of requests to the login endpoint.
2. Each request uses a different username/email to evade per-account limits.
3. The backend looks up credentials and invokes Argon2id verify.
4. Each verification allocates memory and consumes CPU for a period of time.
5. Legitimate requests must wait; queues grow and p95/p99 latency spikes.
6. Containers hit memory limits, get OOM-killed, or restart.
7. Multiple instances face concentrated load; the authentication service loses availability.

**The KDF is not cryptographically broken.** The attacker is exploiting the fact that the application lets an unauthenticated party force the server to pay heavy computational costs nearly without limit.

### Related DoS Forms

| Attack Type | How Load Is Generated | Impact |
| --- | --- | --- |
| **KDF exhaustion** | Sending many failed password verifications. | CPU/RAM busy; legitimate logins slow or fail. |
| **Memory exhaustion** | Triggering many concurrent Argon2id/scrypt operations. | OOM, swapping, container restarts. |
| **Queue exhaustion** | Generating requests faster than KDF completion rate. | Queue swells, timeouts, retry storms. |
| **Account-lockout DoS** | Intentionally submitting repeated wrong entries for a victim. | Legitimate users locked out or forced into recovery. |
| **Registration/reset abuse** | Sending high volumes of signup, reset, or change requests. | New-hash KDFs, email/SMS, and DB overloaded. |
| **Dummy-verification abuse** | Forcing the non-existent account branch to run dummy Argon2id. | Balances timing but increases cost of invalid requests. |
| **Legacy-profile abuse** | Targeting credentials with expensive verifiers or malformed metadata. | CPU/RAM spikes; parser/verifier errors. |
| **Retry amplification** | Clients/gateways auto-retrying when backend slows down. | One initial request spawns multiple KDF operations. |
| **Failover concentration** | Shifting traffic from failed nodes onto fewer remaining nodes. | Surviving nodes handle higher concurrency. |

**DoS protection must preserve the KDF's security properties.** Under overload, the system must control how many requests are admitted into expensive work, rather than silently swapping Argon2id for SHA-256 or lowering cost so every request keeps running.

## 2. Understanding Resource Costs of Argon2id, scrypt, bcrypt, and PBKDF2

Not all KDFs have the same resource profile:

| Algorithm | Key Parameters | Dominant Resource | DoS Risks to Watch |
| --- | --- | --- | --- |
| **Argon2id** | m (memory KiB), t (time cost/passes), p (parallelism/lanes). | RAM and CPU; memory-hard. | Many concurrent requests can allocate large RAM. |
| **scrypt** | N, r, p, dklen. | RAM and CPU; memory-hard. | High N/r can trigger large allocations; p increases work. |
| **bcrypt** | cost/work factor, version. | CPU; work grows exponentially with cost. | High request counts cause CPU saturation; legacy input limit must be handled cleanly. |
| **PBKDF2-HMAC** | PRF, iterations, dklen. | CPU; relatively low memory. | High iterations and high request counts cause CPU exhaustion. |

Argon2id is a common preferred choice for new password hashing when supported by the platform and allowed by policy; bcrypt, scrypt, and PBKDF2 may still appear in legacy systems or compatibility requirements. **All require concurrency bounds and admission control.**

### Argon2id Memory Estimation

If Argon2id uses memory_cost = 65536 KiB, one KDF operation uses roughly 64 MiB of parameter-defined memory.

| Concurrent Verifies | Estimated KDF Memory |
| ---: | ---: |
| 1 | 64 MiB |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |
| 64 | 4 GiB |

This is an **estimate of the memory cost component**, not exact peak RSS. There are also the runtime heap, thread stacks, allocator/native overhead, DB connection pool, web server, caches, and OS. Measure actual RSS/working set on production images and machines.

### scrypt Memory Estimation

For scrypt, core memory is commonly estimated as:

\[
M \approx 128 \times N \times r \quad \text{bytes}.
\]

For example, N = 32768 and r = 8:

\[
128 \times 32768 \times 8 = 33{,}554{,}432 \text{ bytes} \approx 32 \text{ MiB}.
\]

This formula estimates the primary memory buffer, excluding overhead and provider-specific limits. Do not extrapolate total memory from p using one simple formula across all implementations.

### CPU and Cost

- For **bcrypt**, increasing cost by one unit typically roughly doubles work within the same implementation.
- For **PBKDF2**, increasing iterations raises HMAC rounds roughly linearly.
- For **Argon2id**, t adds passes; m enlarges memory; p affects lanes and parallelism.
- For **scrypt**, N/r/p jointly impact CPU, memory, and total work.

Do not benchmark just a single isolated verification. **DoS appears under concurrency and aggregate load**, so measure when many requests run concurrently across surviving nodes.

## 3. Defining a Resource Budget Before Opening Endpoints

A system needs an explicit budget for KDFs rather than letting concurrent requests be determined by open HTTP connections.

Suppose an instance has 2 GiB of memory available specifically for KDFs after subtracting heap, web server, DB pool, and safety margin. With an Argon2id profile of roughly 64 MiB, the theoretical budget allows 32 concurrent operations; in practice it must be lower to maintain headroom.

Illustrative example:

~~~text
Container memory limit:        4 GiB
Runtime + web + DB pools:      1.2 GiB
OS/native safety reserve:      0.8 GiB
KDF budget:                    2.0 GiB

Argon2id memory_cost:          64 MiB
Theoretical slots:             32
Configured max in-flight:      16
Remaining headroom:            reserved for variance/other overhead
~~~

These numbers are not universal configuration recommendations. Use benchmarks and real load to pick max in-flight, rather than dividing memory limit by memory_cost and using the entire quotient.

### Distinguishing Limits

| Limit | Scope | Purpose |
| --- | --- | --- |
| **Request body/input limit** | Per HTTP request. | Prevents huge payloads from consuming parsers/memory. |
| **Per-IP rate limit** | Verified network source. | Curbs bursts from single sources/bots. |
| **Per-identifier rate limit** | Canonicalized identifier or HMAC key. | Stops brute-forcing many passwords on one account. |
| **Global endpoint budget** | Entire service/cluster. | Caps total expensive operations. |
| **Per-process KDF semaphore** | Single process/container. | Protects local RAM/CPU even if Redis is down. |
| **Bounded queue** | Worker pool. | Avoids accepting more work than can be processed. |
| **DB connection/query budget** | Storage. | Prevents DoS from shifting from KDF to DB. |
| **Email/SMS budget** | Signup/reset. | Blocks abuse of external providers outside KDF. |

**Rate limits and KDF semaphores solve two different problems.** One IP may stay under its quota while thousands of IPs attack together; thus a global budget and local concurrency caps are still required.

## 4. Admission Control: Blocking Before Calling KDF

Admission control decides whether a request may enter resource-intensive work. It should sit after cheap, trustworthy checks and **before password verify/hash**.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Bound body and password input"]
    B --> C["Verify trusted proxy/client IP"]
    C --> D["Rate limit IP + identifier"]
    D -->|"Reject"| R["429 / response per policy"]
    D -->|"Admit"| E["Global KDF budget"]
    E -->|"Full"| Q["Bounded queue or 503"]
    E -->|"Slot available"| F["Load credential + validate stored parameters"]
    F --> G["Local KDF semaphore"]
    G -->|"No slot"| Q
    G -->|"Slot"| H["Verify with stored scheme/salt/cost"]
    H --> I["Account/MFA/revision/session policy"]
    I --> J["Authentication result"]
~~~

The exact order can be tuned to balance account enumeration and DB lookup cost, but **KDF must never run without resource bounds**. Some architectures must look up the credential first to select the verifier; in those cases, place global/per-IP limiters before the lookup, then check parameter guards and the semaphore before KDF.

### Admission Must Use Trustworthy Inputs

- Client IPs must come from a configured **trusted reverse proxy/gateway**; never trust client-supplied X-Forwarded-For headers.
- Account identifiers must be canonicalized under the same rules across signup, login, and reset.
- Scheme, cost, and profile must come from the **server-side credential record**, never from the request body.
- Tenant quotas come from authenticated identity or trusted mapping; never let clients spoof another tenant to bypass limits.
- Queue slots and concurrency budgets must be controlled by the service, not by how many connections the load balancer holds open.

### Do Not Use Permanent Lockouts as Rate Limiters

If a few wrong passwords hard-lock an account, an attacker can deliberately lock out victims' accounts. Use progressive throttling, cooldowns, challenges, or risk-based step-up with policies that prevent unauthenticated users from easily causing permanent lockouts.

## 5. Multi-Layered Rate Limiting

No single limiter defends against every form of DoS.

| Layer | Key/Unit | Target | Limitations |
| --- | --- | --- | --- |
| **Edge/WAF** | IP, network, route. | Drop high-volume traffic before hitting app. | NAT/proxies share IPs; IP rotation bypasses. |
| **Per-IP** | Verified IP. | Slow single-source bots. | Distributed botnets have many IPs. |
| **Per-identifier** | HMAC of normalized username/email. | Limit attempts on one account. | Attackers rotate identifiers; key must be protected. |
| **Per-device/risk** | Permitted device/session signals. | Add signal for bots/automation. | Can be spoofed; requires privacy review. |
| **Global KDF budget** | Total KDF operations/in-flight. | Protect expensive resources. | Can reject legitimate users if set too low. |
| **Per-tenant quota** | Trusted tenant ID. | Prevent one tenant from taking all capacity. | Requires fairness and priority policies. |
| **Email/SMS quota** | Recipient HMAC, IP, provider. | Prevent reset/signup abuse. | Must not leak account existence. |

### HMAC Identifiers as Limiter Keys

Do not use raw emails/usernames in Redis keys, metrics, or logs. One option is:

~~~text
normalized_identifier
    -> HMAC(limiter_secret, normalized_identifier)
    -> opaque_identifier_key
~~~

The HMAC key must be protected and versioned. Plain hashing of emails is insufficient to hide guessable identifiers because an attacker can build a dictionary. Opaque HMAC keys are still linkable data; enforce short retention and restrict access.

### Do Not Let Rate Limiters Become a Side Channel

If existing accounts have a separate quota while non-existent accounts do not, 429 responses can facilitate enumeration. Apply identifier-based limiters **to non-existent identifiers as well**, returning generic public responses per policy. Internal systems may distinguish them for investigation, without exposing account existence in responses.

## 6. Local Semaphores and Finite Queues

Distributed rate limits can lose state during Redis failover, network partitions, or service outages. Therefore, **every process still needs a local KDF semaphore** to prevent unbounded RAM allocation.

Illustrative Python pattern:

~~~python
import threading
from contextlib import contextmanager


class KdfCapacityExceeded(Exception):
    pass


class KdfBudget:
    def __init__(self, max_inflight: int):
        self._slots = threading.BoundedSemaphore(max_inflight)

    @contextmanager
    def acquire(self, timeout_seconds: float):
        acquired = self._slots.acquire(timeout=timeout_seconds)
        if not acquired:
            raise KdfCapacityExceeded()

        try:
            yield
        finally:
            self._slots.release()


# Illustrative value; must be benchmarked for memory_cost, RAM, and load.
kdf_budget = KdfBudget(max_inflight=8)


def verify_password(verifier, encoded_hash, candidate):
    with kdf_budget.acquire(timeout_seconds=0.05):
        return verifier.verify(encoded_hash, candidate)
~~~

**Semaphores limit only one process**, not the entire cluster. Running 10 instances with 8 slots each still allows a theoretical cluster peak of 80 KDF operations. Global admission control and autoscaling policies must account for this sum; the local semaphore is the last line of defense per container.

### Queues Must Be Bounded

If every request that fails to grab a slot is pushed into an unbounded queue, the server merely delays RAM exhaustion rather than solving DoS.

- Set a **max queue length** and **max wait time**.
- Queues may prioritize interactive logins over batch rehashes, without letting one priority class starve all capacity.
- When the queue is full, fail fast per response policy instead of holding requests open for tens of seconds indefinitely.
- Ensure cancellation/timeouts handle slot release properly on client disconnect; some native KDFs cannot abort mid-flight, so let the worker finish without pretending RAM was freed.
- Monitor queue wait separately from KDF duration.
- Do not automatically retry a verify request rejected for capacity.

## 7. Never Trust Client-Supplied KDF Parameters

A dangerous design flaw is letting request bodies specify memory_cost, time_cost, bcrypt cost, scrypt N/r/p, or PBKDF2 iterations:

~~~json
{
  "username": "demo@example.test",
  "password": "candidate",
  "memory_cost": 2097152,
  "time_cost": 999
}
~~~

The server could be forced to allocate massive memory or run KDFs far longer than intended. **KDF parameters are server decisions and credential metadata**, not client options.

### Keep Two Flows Separate

**When creating a new hash:**

- Use the current server-managed policy.
- Generate a fresh salt via CSPRNG/library.
- Select Argon2id (or a policy-approved KDF) with benchmarked parameters.
- Store the encoded hash/metadata and policy/input profile version.

**When verifying a stored hash:**

- Read scheme, variant, salt, and cost from the credential record.
- Accept only schemes/formats/versions on the allowlist.
- Check resource bounds before invoking KDF.
- Verify using the exact stored parameters.
- Only after a match consider rehashing under the new policy.

### Parameter Guards

A corrupted or tampered PHC record may declare excessive memory or time. A guard must reject it before KDF:

~~~python
def guard_argon2_params(info):
    # Illustrative thresholds; must match policy and legacy inventory.
    if info.scheme != "argon2id":
        raise ValueError("Unsupported scheme")
    if info.version != 19:
        raise ValueError("Unsupported Argon2 version")
    if not (8 * 1024 <= info.memory_kib <= 256 * 1024):
        raise ValueError("Memory outside approved range")
    if not (1 <= info.time_cost <= 10):
        raise ValueError("Time cost outside approved range")
    if not (1 <= info.parallelism <= 8):
        raise ValueError("Parallelism outside approved range")
    if not (8 <= info.salt_len <= 64):
        raise ValueError("Invalid salt length")
    if not (16 <= info.hash_len <= 64):
        raise ValueError("Invalid digest length")
~~~

These bounds are **illustrative examples**, not universal standards. If legacy inventory holds valid hashes outside these thresholds, handle migration intentionally rather than permitting unbounded parameters or blocking many users without recovery.

For scrypt, verify N is a power of 2 per common APIs and r/p/dklen are integers on the allowlist; for PBKDF2, allowlist PRF and iterations; for bcrypt, verify prefix/version and cost. Do not rely solely on regexes to declare a hash valid; verify with a supported library.

## 8. Bounding Password Input Size and Request Bodies

Password hashing can be abused even before entering KDF if the application accepts huge strings, parses massive JSON payloads, or converts Unicode repeatedly.

Include:

- HTTP body size limits at the gateway and application.
- Character/byte limits on password inputs per policy, accounting for Unicode encoding.
- Never silently truncate passwords; truncation can make two different passwords collapse to the same input.
- Do not arbitrarily trim whitespace or normalize Unicode unless specified by the input profile.
- Use identical input preparation for signup, login, change, and reset.
- Bound username/email, header, and other field sizes before lookup.
- Avoid creating multiple copies of password bytes in logs/traces/exceptions.
- Do not retain password input in queues longer than needed; never persist to message brokers.

### Limits Must Remain Compatible With Existing Users

If the application previously allowed very long passwords, setting a lower new limit can lock out legitimate users. Review existing contracts, choose a policy-compliant limit high enough, inform users when creating/changing passwords, and plan legacy support.

**Never use bcrypt's 72-byte truncation as a general input-limiting mechanism.** Many bcrypt implementations enforce a 72-byte limit or behave differently across versions. Follow your specific library and maintain a compatible input profile; never truncate passwords silently.

## 9. Anti-Enumeration Dummy Verification Can Become a DoS Multiplier

Some systems run a dummy Argon2id hash when a username does not exist to reduce timing side channels. While useful, attackers can send countless random usernames to force the server to run a dummy KDF every time.

**Anti-enumeration and DoS protection must be designed together.**

~~~text
Request fails admission control
    -> run neither real KDF nor dummy KDF

Request passes admission control
    -> account exists: verify guarded stored hash
    -> account does not exist: verify provisioned dummy hash

Both branches
    -> generic response per policy
    -> internal metrics separate dummy/real without public exposure
~~~

### Rules for Dummy Hashes

- Generate the dummy hash **once at provisioning/deploy**, never per request.
- Use an approved profile and update it cleanly when policy changes.
- Never let clients select the dummy scheme/cost.
- Dummy verification passes through the **same semaphore, global KDF budget, rate limits, and timeouts** as real verification.
- Emit a dummy invocation metric to measure load generated by this branch.
- Ensure the dummy hash can never issue a session or be stored as a fake account's credential.
- If the service supports multiple legacy schemes/costs, a single dummy Argon2id does not guarantee perfect timing equalization; evaluate your threat model and migration.
- Never run every legacy KDF on each request to match timing; that cost becomes a DoS vector.

You may return a generic throttled/service-busy response before KDF when the admission budget is exhausted. This does not leak account existence if the decision occurs **before branching on the credential** and is applied consistently. Never run unbounded dummy KDFs just to force identical timing when the server is already overloaded.

## 10. Protecting Every Endpoint That Can Generate KDF Workload

Login is not the only path calling password hashing:

| Endpoint | KDF Operation | Protection |
| --- | --- | --- |
| **Login** | Verify stored hash. | Rate limits, parameter guard, semaphore, bounded queue. |
| **Signup** | Hash new password. | IP/identifier/global quotas, email abuse controls, KDF budget. |
| **Password change** | Verify old password + hash new password. | Can run two KDFs; bound total cost, step-up, and rate limit. |
| **Password reset** | Hash new password after token verification. | One-time token, rate limit, KDF budget, outbox. |
| **Account recovery** | May hash new password or verify credential. | Throttle by account/IP and recovery state. |
| **Rehash-on-login** | Verify old + hash new. | Never run unbounded rehash; measure total KDF per flow. |
| **Admin credential rotation** | Hash new password or service secret. | Admin quota, audit, worker concurrency. |
| **Migration batch** | May hash data or run test verifies. | Cannot rehash old password hashes without original password; cap batching and avoid production path. |

Password changes can execute **one verify + one new hash**; rehash-on-login can also execute **verify + new hash**. Thus a successful request can consume nearly twice the work of a mismatch. Dashboards should measure **KDF operations per flow** and break down operation=verify/hash_new/rehash.

### Work Prioritization

- **Interactive login verify:** enough priority to avoid making legitimate users wait indefinitely.
- **Password change/reset:** important, but needs explicit quotas/queues.
- **Background migration/rehash:** lower priority; can pause when auth traffic rises.
- **Synthetic health checks:** low frequency and bounded.

Do not let background migration exhaust RAM when login traffic rises; nor let one prioritized endpoint class consume the entire KDF pool.

## 11. Fairness and Multi-Tenancy: Preventing One Customer From Exhausting Capacity

In a SaaS system, one large or compromised tenant can consume most KDF slots. With only a global limit, that tenant can block other tenants from logging in.

Fairness layers:

1. **Global ceiling:** total cluster in-flight KDFs never exceed the safety budget.
2. **Per-tenant quota:** bounds how much capacity one tenant can occupy; tenant identity must be trustworthy.
3. **Per-IP/account limits:** curtails smaller localized abuse sources.
4. **Weighted fair queue:** allocates service turns by policy-approved weights/account classes.
5. **Reserved capacity:** reserves a slice of slots for admin/security-critical or recovery flows if explicitly required.
6. **Queue isolation:** background rehashes do not block interactive logins.
7. **Noisy-neighbor metrics:** track throughput/rejections per tenant cohort using bounded-cardinality labels.

**Never let clients self-declare a tenant ID** to choose a quota. Derive tenant mapping from authenticated domains/sessions/tokens or server-side lookups. For pre-auth logins, design fair allocation without revealing account existence.

Fairness does not mean dropping the global ceiling. Tenants with individual quotas can still OOM the cluster if no global ceiling exists.

## 12. Autoscaling and Failover Do Not Solve KDF DoS Automatically

When KDF queues grow, an autoscaler may add pods. However, Argon2id needs RAM and native CPU; booting new pods takes time, node pools can run out of capacity, and every new pod increases how many KDFs can run concurrently.

### Common Autoscaling Mistakes

- **Scaling solely on CPU:** Argon2id can be RAM-bound before CPU; CPU looks low while containers sit near memory limits.
- **Scaling on unbounded queues:** an attacker builds a long queue, the autoscaler keeps adding workers, infrastructure bills climb while the backlog keeps growing.
- **Scaling out without a global budget:** total concurrency grows with pod count, inadvertently raising KDF load.
- **Scaling in too fast:** pods running active KDFs are terminated, causing retries/latency and failing legitimate requests.
- **Failover traffic concentration:** node count halves, while limiters and per-process semaphores stay at old values; surviving nodes OOM.
- **Cross-region cold start:** backup regions have unwarmed libraries/secrets or insufficient memory capacity.

### Scaling Rules

- Set a **max cluster KDF budget** based on cluster RAM/CPU and KDF policy.
- As pods are added, redistribute slots cleanly rather than multiplying global concurrency indefinitely.
- Scale using **queue wait, KDF in-flight, RSS, CPU, rejections, and latency**, never a single metric.
- Run N-1/region-loss capacity tests and enforce load caps during failover.
- Drain pods before termination; avoid interrupting native KDFs mid-flight when possible.
- Enforce gateway admission control so queues do not balloon while autoscaling reacts.
- When capacity runs out, return 429/503 with appropriate retry guidance; never bypass KDF.
- **Never lower m/t/p or cost when scaling falls short.** Policy changes require review, benchmarking, and a separate rollout.

## 13. Retries, Timeouts, and Circuit Breakers

When KDFs or dependencies slow down, clients/gateways may retry automatically. If every retry triggers a new KDF, one initial login can multiply into several CPU/RAM operations.

- Never auto-retry **password verify** just because KDF is slow or rejected for capacity.
- Retrying DB lookups may fit policy, but never replay the whole auth flow without knowing the prior request's state.
- Use gateway/application timeouts and queue wait timeouts; an already-started native KDF may not stop immediately when the client disconnects.
- Prevent retry storms using exponential backoff with jitter on internal components permitted to retry.
- Circuit breakers should stop accepting new work when dependencies/worker pools are unresponsive, without opening a verifier bypass.
- Distinguish 429 for rate limits from 503 for service capacity/dependencies; public responses must still avoid revealing account existence.
- Use idempotency/operation IDs for password resets/changes and outboxes; a timeout after commit must not cause the server to blindly overwrite credentials.

**Never park verify requests in an unbounded queue waiting for capacity to recover.** A queue is a finite buffer, not storage for a DoS attack.

## 14. Overload Responses: Controlled Rejection Without KDF Downgrade

When admission control rejects a request, use a designed response:

| Cause | Appropriate Response | Notes |
| --- | --- | --- |
| Per-IP/identifier quota exceeded | 429 Too Many Requests. | Do not leak account existence; apply consistently across identifiers. |
| Global KDF capacity exhausted | 503 Service Unavailable or 429 per API contract. | Do not invoke KDF; optionally include Retry-After. |
| Queue full/wait timeout | 503 or generic overload response. | Do not hold connections open indefinitely. |
| DB/KMS dependency unavailable | 503. | Do not disguise as password mismatch or drop pepper. |
| Invalid/unsupported hash format | Generic public auth failure; internal alert. | Fail closed, no weak fallback. |
| Password mismatch | 401 generic invalid credentials. | Do not reveal account status. |

It is not always necessary to return 429 for every case. What matters is that **responses do not distinguish existing/non-existing accounts within the same status group**, and no session is issued without KDF verification.

### Never Fake HTTP 200

Some systems return HTTP 200 with a generic message for all login failures to hinder enumeration. While permissible per contract, never use 200 to mask a request that **never ran KDF due to overload** and log it as a password mismatch. Internally, distinguish throttled, capacity rejection, dependency error, and mismatch.

## 15. Metrics for Early Detection of KDF DoS

At minimum, collect:

| Metric | Type | Meaning |
| --- | --- | --- |
| auth_kdf_operations_total{operation,scheme,result} | Counter | Total verifies/hashes/rehashes by outcome. |
| auth_kdf_duration_seconds{operation,scheme} | Histogram | KDF execution time. |
| auth_kdf_queue_wait_seconds{operation} | Histogram | Time spent waiting for a slot before KDF runs. |
| auth_kdf_inflight{operation} | Gauge | KDF operations currently running in the process. |
| auth_kdf_queue_depth{pool} | Gauge | Waiting jobs in the bounded queue. |
| auth_kdf_capacity_rejected_total{reason} | Counter | Requests rejected before KDF. |
| auth_kdf_memory_rss_bytes | Gauge | Process/container memory in use. |
| auth_kdf_oom_restarts_total | Counter | Container OOM/restart count. |
| auth_rate_limit_decisions_total{control,decision} | Counter | Allow/throttle/degraded decisions. |
| auth_login_terminal_total{result} | Counter | Deduplicated final outcomes of login flows. |
| auth_password_rehash_total{result} | Counter | Attempted/committed/conflict/failed. |
| auth_dependency_errors_total{dependency} | Counter | DB, Redis, KMS, session provider errors. |

Labels must be finite enums: scheme, operation, result, pool, bounded region/service. **Never use usernames, emails, full IPs, arbitrary tenant IDs, passwords, hashes, salts, peppers, or request IDs as metric labels.**

### Illustrative PromQL

KDF capacity rejection ratio:

~~~promql
sum(rate(auth_kdf_capacity_rejected_total[5m]))
/
clamp_min(
  sum(rate(auth_kdf_operations_total[5m]))
  + sum(rate(auth_kdf_capacity_rejected_total[5m])),
  1
)
~~~

p95 KDF duration by scheme:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_kdf_duration_seconds_bucket{operation="verify"}[5m])
  )
)
~~~

Total KDF in-flight:

~~~promql
sum(auth_kdf_inflight)
~~~

These queries are **examples**; match actual metric names and exporter histogram types. When there is no traffic or scrapes are missed, display N/A/no data rather than treating missing data as 0% overload. Measure rejections separately from mismatches: a request rejected before KDF is not a wrong password.

### Signs of DoS

- KDF in-flight continuously hitting its ceiling.
- Queue wait climbing alongside p95/p99 login latency.
- Capacity rejections, 429/503s, and OOMs rising.
- Mismatches surging across many IPs/identifiers; possible brute force requiring correlation with other signals.
- Dummy verifies dominating KDF workload.
- One tenant or route consuming most slots.
- DB lookup latency or Redis limiter latency rising ahead of KDF.
- After failover, per-instance in-flight doubling even though total request rate is nearly unchanged.

## 16. Load Testing and Chaos Testing

Do not benchmark only a single Argon2id call. Test **concurrent load, bounds, and rejection behavior**.

### Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Legitimate logins at normal concurrency | KDF completes, p95/p99 within SLO. |
| Many wrong passwords from one IP | IP limiter blocks before KDF exceeds budget. |
| Many IPs trying one identifier | Identifier limiter sheds load without permanently locking victim. |
| Many random usernames | Global KDF budget caps total dummy/real verifies. |
| Non-existent username | Dummy KDF (if used) passes through the same semaphore/queue budget. |
| Oversized request body/password | Rejected before parser/KDF per input limits. |
| PHC declaring huge m/t/p | Parameter guard fails closed before KDF allocation. |
| Corrupted hash/unsupported scheme | No weak fallback invoked, no session created. |
| Signup/reset flood | Endpoint quotas and email provider limits take effect. |
| Rehash-on-login under high load | Background/new-hash budget does not starve interactive verify slots. |
| Redis failover losing counters | Local semaphore and global/edge protections still operate. |
| Half of auth instances die | Surviving nodes do not OOM; admission sheds load to match capacity. |
| Slow autoscaling | Queue stays bounded; excess requests rejected cleanly. |
| Client disconnect during KDF | Worker finishes/releases slot cleanly; no leaked slots. |
| Gateway retries | Does not multiply KDF requests unboundedly. |
| One tenant sends heavy load | Fairness/quotas prevent monopolizing the entire pool. |
| KMS/pepper outage | Fails closed for key-dependent credentials; pepper never dropped. |
| Metrics exporter down | KDF controls keep running; telemetry outage triggers alert. |

### Stepwise Load Test

1. Use synthetic accounts provisioned with Argon2id/scrypt/bcrypt/PBKDF2 hashes.
2. Start at low load to establish baseline latency/RAM/CPU.
3. Step up concurrency while watching queues, RSS, and rejections.
4. Generate wrong-password traffic from one IP, many IPs, and many identifiers.
5. Generate signup/reset/rehash traffic alongside logins.
6. Simulate Redis loss and partial auth node failure.
7. Confirm KDF budget never exceeds limits, queues never grow unbounded, and nodes do not OOM.
8. Confirm KDF policy remains intact; excess requests are rejected before KDF.
9. Verify generic responses and telemetry leak no identifiers/secrets.
10. Reconcile metrics against actual requests and KDF invocations.

Never use production passwords/hashes or real user lists in load tests. Never run flood tests in production without approval, blast-radius limits, and a test-stop runbook.

## 17. Practical Scenario: Login Latency Spikes and Containers OOM

A service uses Argon2id with memory_cost 64 MiB. Normally each instance caps concurrent verifies at 8. Following an anomalous traffic surge, login p99 jumps from under a second to several seconds and containers begin OOMing.

### Investigation Order

1. **Check KDF in-flight:** Is it pinned at 8 slots continuously?
2. **Check queue depth/wait:** Is an oversized queue building up?
3. **Check RSS:** Does peak memory align with concurrency or is there a memory leak/allocator overhead?
4. **Analyze request sources:** Single IP, many IPs, random usernames, signup/reset flood, or dummy verify?
5. **Check limiters:** Did Redis fail over or lose keys/counters? Are trusted proxy IPs parsed accurately?
6. **Check parameter guard:** Are there records with abnormal hash costs or invalid metadata?
7. **Check gateway retries:** Is one request being retried into multiple KDF operations?
8. **Check node loss/autoscaling:** Did traffic concentrate onto fewer instances?
9. **Reduce admission:** Lower requests admitted to queue/KDF to match reviewed capacity; never lower Argon2id cost.
10. **Recover gradually:** Watch login success, queues, RAM, rejections, rate-limit mode, and MFA/session behavior.

### Actions to Take

- Enable or tighten the **global KDF admission budget**.
- Apply edge/WAF and per-IP/per-identifier limiters with protected keys.
- Lower queue length and queue wait timeout.
- Temporarily pause background rehash/batch work.
- Throttle noisy-neighbor tenant traffic per defined quotas.
- Scale compute/RAM if the capacity plan allows, maintaining safe concurrency ceilings.
- Return 429/503 per contract when additional KDF work cannot be accepted.
- Investigate limiter/Redis/KMS/DB dependencies and deploy fixes.

### Actions Never to Take

- Switch verification to SHA-256(password).
- Edit m/t/p in PHC strings or lower bcrypt cost for all accounts.
- Drop pepper when KMS is slow.
- Raise concurrency indefinitely to preserve throughput.
- Create an unbounded queue hoping autoscaling will catch up.
- Disable MFA or rate limiting.
- Treat every capacity rejection as a password mismatch.

**Restore availability by managing admission and capacity**, never by silently altering password protection levels.

## 18. Production Checklist

1. **Benchmark every KDF/profile** on production hardware; measure single requests and concurrency, p95/p99, and peak RSS.
2. **Calculate KDF memory budget** from container limits, runtime overhead, and safety reserve; never allocate all RAM to slots.
3. **Set global and per-process KDF ceilings**, semaphores, and finite queues.
4. **Rate limit before KDF** by trusted IP, normalized identifier, endpoint, and global capacity.
5. **Never accept KDF parameters from clients**; stored metadata must be allowlisted and guarded before verification.
6. **Bound request bodies and password inputs** without truncating or normalizing passwords outside the input profile.
7. **Protect login, signup, change, reset, recovery, and rehash** since all can invoke KDF.
8. **Budget dummy verification** and route it through the same limiters/semaphores; measure dummy load separately.
9. **Avoid permanent account lockouts** as brute-force mitigation; prevent attackers from DoSing victims.
10. **Enforce fairness by tenant/route/operation**, with a global ceiling and approved reserved capacity.
11. **Separate interactive verify from background rehash/hash-new**, pausing batch work when auth load is high.
12. **Ensure autoscaling/failover has an N-1 capacity plan**; never multiply concurrency by pod count or lower KDF cost.
13. **Bound retries/timeouts/circuit breakers** to avoid retry storms or unbounded queues.
14. **Provide clear overload responses**: 429/503 per contract; never issue sessions without verification.
15. **Metrics cover in-flight, queue, duration, RSS, rejections, OOMs, and limiter state**, with no identifiers/secrets.
16. **Run load/chaos tests** with synthetic accounts, many IPs, random usernames, Redis outages, node loss, and retries.
17. **Ensure failover preserves rate limits and key policies**; KMS/pepper errors fail closed by design.
18. **Never auto-downgrade Argon2id/bcrypt/scrypt/PBKDF2** for availability; policy changes require review, benchmarking, and versioned rollouts.

**Key takeaway:** DoS via password hashing occurs when an attacker forces the server to execute too many expensive KDF operations, especially memory-hard Argon2id/scrypt. Systems need **pre-KDF admission control, multi-layered rate limiting, parameter guards, local/global concurrency budgets, finite queues, fairness, overload responses, and CPU/RAM/latency observability**. Dummy verification helps mitigate account enumeration but also consumes resources and must share the same limits. Under overload, controlled request rejection preserves password hash protection; silently lowering costs or skipping checks creates far greater risk.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [Python argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python hashlib — scrypt and PBKDF2](https://docs.python.org/3/library/hashlib.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Capacity figures in this lesson are illustrative examples; benchmark and validate against your actual runtime, KDF library, container limits, and real traffic before deployment.
