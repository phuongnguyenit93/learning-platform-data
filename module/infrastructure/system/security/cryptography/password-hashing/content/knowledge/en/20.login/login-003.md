# Login Rate Limiting

A system using Argon2id with unique salts and appropriate cost parameters can still be attacked by sending continuous login requests. Adversaries do not necessarily need to obtain the database: they can test passwords directly against the login API, use leaked password lists, or guess one common password across many accounts. **Login rate limiting** is the mechanism that bounds the frequency and volume of authentication work a source or target can request within a time window, reducing the effectiveness of **online** guessing and protecting server resources.

The **"Login Rate Limiting"** lesson belongs to the **Login** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module's objective is storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salts, tuning cost, upgrading hashes, and securing the login flow. In this lesson, the focus is on **designing multi-layered online limits, choosing counting algorithms, preventing account enumeration and malicious account lockouts, protecting KDF resources, and operating across multi-instance systems**.

## 1. Which attacks does rate limiting address?

First, distinguish **online** from **offline** guessing:

| Characteristic | Online guessing | Offline guessing |
| --- | --- | --- |
| What does the attacker have? | Login API or UI | Exposed copy of password verifier/salt/cost |
| What must each guess do? | Send a request to the authentication server | Compute hashes on the attacker's own hardware |
| Does API rate limiting help directly? | **Yes**, when properly enforced on the auth path | **No**, because attempts never pass through the API |
| Appropriate defenses | Rate limiting, abuse detection, MFA, session management | Dedicated password KDF, unique salt, work factor, DB/backup protection |

**Rate limiting does not replace password hashing.** A database storing plain `SHA-256(password)` remains vulnerable to offline cracking even if the API allows only one login per minute. Conversely, using high-cost Argon2id/scrypt alone does not stop someone from trying common passwords through the API.

Three common online attack patterns:

1. **Per-account brute force:** trying many passwords against one login identifier, potentially from one or many IP addresses.
2. **Password spraying:** trying a few common passwords across many accounts, keeping attempts per account low to evade per-account lockout thresholds.
3. **Credential stuffing:** trying username/password pairs leaked elsewhere, often distributed across many IPs, devices, or network ranges.

Each pattern distributes traffic differently. Therefore, **a single threshold by IP or by account is insufficient for all scenarios**.

## 2. Where does rate limiting sit in the login flow?

A sound authentication path checks request admission **before running the resource-intensive password KDF**, then combines that with recording outcomes after verification:

```mermaid
flowchart TD
    A[Login request over HTTPS] --> B[Payload limits and origin validation]
    B --> C[Pre-KDF rate limit: source + attempted identifier + global]
    C --> D{Admitted for processing?}
    D -->|No| E[Reject/throttle with controlled response]
    D -->|Yes| F[Read password verifier from DB]
    F --> G[Validate algorithm, format, cost, and KDF budget]
    G --> H[Verify password using stored salt/cost]
    H --> I{Result}
    I -->|Mismatch| J[Record failure, update risk signals]
    I -->|Verifier error| K[Fail closed, technical alert]
    I -->|Match| L[Check step-up/MFA and account status]
    L --> M{All auth steps passed?}
    M -->|No| N[No session issued; separate MFA limits]
    M -->|Yes| O[Create secure session and consider rehash]
```

**Two enforcement layers have distinct goals:**

- **Pre-KDF admission control:** counts requests regardless of whether the account is resolved or the password is right or wrong. This layer reduces an attacker's ability to make the server execute Argon2id, bcrypt, scrypt, or PBKDF2 unboundedly.
- **Post-verify failure/risk counters:** observe wrong passwords, multi-account probing, new devices, or abnormal behavior; used to require extra verification, backoff, or alerts. Do not confuse these counters with pre-KDF resource limits.

Before spending hashing cost, the application can check request size, identifier syntax, rate limiters, and concurrent verifications. However, **never use prechecks to reveal account existence**; public decisions must behave consistently for real and non-existent identifiers.

## 3. Choosing rate-limit subjects: not just by IP

A login request carries multiple context dimensions: network origin, the identifier the user attempts, the internal account if found, session or device (if any), tenant, and risk indicators.

| Limit key | Helps defend against | Limitations or risks |
| --- | --- | --- |
| **By IP / IP range** | Request bursts from one origin, simple KDF DoS | Many legitimate users share NAT/proxies; botnets hold many IPs |
| **By attempted identifier** (normalized email/username) | Distributed guessing against one account across many IPs | Adversaries can deliberately slow down a specific identifier |
| **By real account** | Signals tied to an existing resolved account | Applying only to real accounts causes enumeration; hard lockouts are abusable |
| **By tenant or organization** | Detecting broad spraying within one organization | Must avoid letting a few attackers disrupt an entire tenant |
| **By recognized session/device** | Distinguishing higher- vs. lower-trust behavior | Clients can clear cookies or spoof fingerprints; never rely on this alone |
| **Service-wide / KDF cluster** | Capping total load during spikes | Overly tight limits impact all users |
| **Network or auxiliary risk signals** | Aiding botnet/credential stuffing detection | IP reputation, ASN, or fingerprints have inaccuracies, privacy concerns, and false positives |

### Keys by attempted identifier must exist for non-existent accounts too

An anti-pattern is limiting only by `account_id` after a successful lookup, then returning "too many attempts" exclusively for real accounts. Outsiders can compare responses to infer which identifiers exist.

A safer approach is to normalize the **attempted login identifier**, create the corresponding limit key **regardless of whether the account exists**, and handle responses uniformly at the API level. For applications with multiple identifier types, normalization rules must match lookup rules: never blindly `lower()` all usernames if product rules differ.

Do not store plaintext emails/usernames in Redis keys or broadly accessible metrics. You can derive a pseudonymous key via **HMAC with a server secret** over the normalized identifier:

```text
normalized = canonicalize_identifier_as_login_lookup(raw_identifier)
subject_key = "login:subject:" + HEX(HMAC-SHA256(server_secret, normalized))
```

**This HMAC key is not a password hash salt.** It makes rate-limiter keys harder to read directly. Manage the secret and key versions properly, and never log the original identifier or expose the secret. HMACing identifiers also does not automatically eliminate all personal-data risks in telemetry.

### IPs behind reverse proxies

Never trust client-supplied `X-Forwarded-For` headers directly unless a **trusted proxy chain** is configured. Applications must extract the client address determined by a trusted gateway/reverse proxy rather than trusting every hop in the header. For IPv6, consider prefix-based policies to reduce evasion via address rotation, without grouping ranges so broadly that legitimate users suffer.

## 4. Rate-limiting algorithms and trade-offs

Three algorithm families are commonly used:

| Algorithm | Idea | Strengths | Limitations |
| --- | --- | --- | --- |
| **Fixed window counter** | Counts requests inside fixed time buckets | Simple, low state, easy to execute atomically | Allows bursts straddling window boundaries |
| **Sliding window** | Counts over a rolling interval via event logs or bucket approximation | Smoother around boundaries | Requires more state or approximation; must manage TTL/memory |
| **Token bucket** | Holds up to max tokens; refills over time; each request consumes one token | Permits small bursts while bounding average rate | Requires atomic updates and careful capacity/refill tuning |

### Fixed window

Suppose an experimental limit allows **10 requests per 60 seconds**. A counter can allow 10 requests at the end of one window and 10 requests at the start of the next: **20 requests in a very short span**. That is why fixed windows are easy to build but do not smooth bursts like sliding windows or token buckets.

### Sliding window

A sliding-window log stores timestamps of requests within the recent interval and counts them. This offers per-timestamp precision but consumes memory if storing individual events; it requires TTLs, size caps, and protection against unbounded key creation. Bucket-based variants reduce memory at the cost of small boundary approximations.

### Token bucket

Let `capacity=B` be maximum tokens and `refill_rate=R` be tokens added per second. If previously there were `tokens_old` tokens and `Δt` seconds have elapsed:

```text
tokens_new = min(B, tokens_old + R × Δt)

If tokens_new >= 1:
    allow, then tokens_new -= 1
Else:
    reject/throttle
```

For example, `B=5` and `R=1/12 token/sec`: an origin can send up to five closely spaced requests from a full bucket, recovering at an average rate of roughly one token every 12 seconds over the long run. **This is a mathematical example only**, not a universal production threshold.

**There is no single threshold suitable for every system.** Consumer apps, enterprises with many employees behind shared NAT, or high-throughput authentication APIs have different distributions and false-positive tolerances. Measure legitimate traffic, assess your threat model, and test attack scenarios in authorized environments.

## 5. Multi-layered configuration instead of one rigid threshold

A policy can combine independent layers:

```text
Layer A: Network IP/prefix limit before spending CPU
Layer B: Attempted identifier limit across IPs
Layer C: Failure tracking and risk signals per account/tenant
Layer D: Cluster-wide limits and concurrent password KDF caps
Layer E: Dedicated limits for MFA / password reset
```

Layers do not have to use the same algorithm. For instance, source buckets might use a token bucket to absorb small bursts; per-account failure signals might use a sliding window; and KDF workers might use a semaphore/queue capping parallel hashing.

**Sample thresholds in this lesson like 30 requests/min/IP or 10 requests/5 min/identifier are LAB numbers**, not recommendations to copy directly. Where many users share one IP, an overly tight IP-only limit causes denial of service for legitimate users. With account-only lockouts, adversaries can intentionally lock out a victim's account.

Instead of a rigid "lock account for 24 hours after five wrong tries," evaluate options like **progressive backoff, additional challenges, MFA/step-up, risk signals, and security notifications**, combined with account recovery. These controls themselves must be bounded so attackers cannot turn them into harassment or long-term user lockouts.

```mermaid
flowchart LR
    A[Login request] --> B[Network source limit]
    B --> C[Attempted identifier limit]
    C --> D[Cluster/instance KDF budget]
    D --> E[Verify with password hasher]
    E --> F[Count failures, detect spraying/stuffing]
    F --> G[Step-up/MFA or complete authentication]
```

## 6. Python lab: simulating a single-process token bucket

The following example uses only Python's standard library with a lock protecting bucket updates to illustrate **token refill pacing** and separating IP source from login identifier. It is **not a production rate limiter**: state lives only in one process's RAM, is lost on restart, is not shared across instances, and can grow memory unboundedly if clients send endless distinct keys.

```python
import hmac
import hashlib
import secrets
import threading
import time


class InMemoryTokenBucket:
    def __init__(self):
        self._lock = threading.Lock()
        self._states = {}  # key -> (tokens, last_refill_time)

    def consume(self, key: str, *, capacity: float, refill_per_sec: float):
        now = time.monotonic()
        with self._lock:
            tokens, last = self._states.get(key, (capacity, now))
            elapsed = max(0.0, now - last)
            tokens = min(capacity, tokens + elapsed * refill_per_sec)
            if tokens < 1.0:
                self._states[key] = (tokens, now)
                return False
            self._states[key] = (tokens - 1.0, now)
            return True


# Temporary secret for LAB use only. In production, the secret is stable
# across nodes and fetched from a secret manager.
DEMO_HMAC_KEY = secrets.token_bytes(32)
limiter = InMemoryTokenBucket()


def pseudonymous_subject_key(normalized_identifier: str) -> str:
    digest = hmac.new(
        DEMO_HMAC_KEY,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return "login:subject:" + digest


def may_begin_password_verify(
    trusted_source_key: str, normalized_identifier: str
) -> bool:
    # LAB example; these numbers are not production thresholds.
    source_ok = limiter.consume(
        "login:source:" + trusted_source_key,
        capacity=30,
        refill_per_sec=30 / 60,
    )
    if not source_ok:
        return False

    subject_ok = limiter.consume(
        pseudonymous_subject_key(normalized_identifier),
        capacity=10,
        refill_per_sec=10 / 300,
    )
    return subject_ok


# trusted_source_key: network source determined by trusted proxy.
# normalized_identifier: normalized using the exact account lookup rules.
# Every identifier gets a bucket, even non-existent accounts.
for i in range(3):
    print(
        "attempt", i + 1,
        may_begin_password_verify("198.51.100.0/24", "sample@example.test"),
    )
```

Key points when reading this example:

- Each request **checks the source first**, then the identifier; an abusive source cannot trigger unlimited CPU-heavy verifications.
- A new bucket starts full; tokens then recover at `refill_per_sec`.
- The key for the attempted identifier is pseudonymized via HMAC; do not blindly lowercase, trim whitespace, or alter emails inconsistently with lookup policy.
- Two independent `consume()` calls **do not form a single atomic transaction across both keys**: if the source consumes a token and the subject check blocks, the source token remains spent. This is a conservative model; when designing real policies, understand the side effects and avoid racy subtract/refund logic.
- Using `threading.Lock` only protects threads **within the current process**; it does not share across processes, provide TTLs, or cap key counts. Never deploy this snippet as a defense across multiple instances.

## 7. Distributed rate limiting: why are atomic operations required?

An application running across multiple login servers cannot rely on per-node counters. If each node allows 10 attempts, total attempts across 10 nodes can far exceed the intended threshold. You need a **shared** counter or distributed rate-limiter solution with well-defined consistency properties.

With Redis, a common mistake is issuing `GET` followed by `SET` without atomicity. Under concurrent requests, both can read the stale count and overwrite one another, allowing limits to be bypassed. Redis Lua scripts enable atomic **single-key updates**.

### Redis Lua example: simple single-key window counter

```lua
-- KEYS[1]: a limiter key built from pseudonymized source/identifier
-- ARGV[1]: window_ms, e.g. 60000
-- ARGV[2]: limit, e.g. 30
-- Returns [allowed (0/1), count, ttl_ms].
-- All parameters must be validated by the server before calling the script.

local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not window_ms or not limit or window_ms < 1 or limit < 1 then
    return redis.error_reply("invalid limiter parameters")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end
local ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0
if count <= limit then
    allowed = 1
end
return {allowed, count, ttl_ms}
```

The script illustrates a **fixed window starting on the first attempt** and does not smooth bursts near boundaries. Because `INCR` and `PEXPIRE` run inside the same script, updating a single key avoids read-modify-write races. Still, it is **not a complete rate limiter**:

- **Key count limits and TTL:** attackers can vary endless usernames/IPs to create new keys. Bound inputs, set TTLs, monitor Redis memory, and apply source/global limits ahead of high-cardinality keys.
- **Counter growth limits:** continuing to `INCR` blocked requests can drive values high within a window; consider storage bounds, integer limits, and abnormal behavior.
- **Multiple keys:** checking both IP and identifier via two script calls performs two **separate** atomic operations, not one joint transaction. Redis Cluster also enforces hash-slot rules on multi-key operations; never assume a multi-key script works across slots.
- **Redis outages:** if the counter store is unavailable, enforce a controlled policy (such as temporary rejection or an evaluated strict local fallback), never silently dropping all controls and allowing unbounded KDF execution.
- **Clocks and clusters:** fixed/sliding windows or token buckets require consistent timekeeping; do not rely arbitrarily on drifting node clocks.

Real systems should use a maintained rate-limiting implementation with atomicity, expiration, monitoring, fault tolerance, and multi-tenant support. Choosing fixed window, sliding window, or token bucket must reflect burst requirements, throughput, and storage cost—not merely code simplicity.

## 8. Account lockout, backoff, and legitimate user experience

Hard-locking an account after a few failures sounds appealing, but an attacker can **deliberately submit wrong passwords for a victim's account** to block the real owner from logging in. This is *denial of service via lockout*.

| Response | Advantages | Risks | When to consider |
| --- | --- | --- | --- |
| Temporary IP/prefix limit | Stops bursts at the source | NAT/CGNAT shares IPs among many valid users; distributed botnets | Baseline layer, with tuned thresholds and false-positive monitoring |
| Attempted-identifier limit | Slows distributed guessing on one account | Adversary can slow down a victim | Combined with source layer, step-up, and recovery |
| Exponential backoff | Increases wait time on repeated tries | Maliciously triggered delays can impact real users | Apply a maximum cap, avoid unbounded delays |
| Risk-based CAPTCHA/challenge | Raises automation cost in some scenarios | Bypassable, impacts accessibility | Supplemental control, never replaces password KDF/MFA |
| Step-up/MFA | Reduces account takeover even when password is known | Requires recovery flows and push-fatigue protection | When risk rises or for sensitive operations |
| Extended hard lockout | Blocks requests on the account | Targeted denial-of-service, increases support load | Only when explicitly required, with carefully designed unlock policies |

**Never automatically reset all risk signals immediately upon a correct password** if the user has not yet passed MFA: an attacker with a leaked password but no second factor could exploit this to clear counters. Counter clearing/decay policies should depend on **full authentication completion** and signal type, alongside reasonable expiration.

Notifying account owners of suspicious activity can help, provided notification spam is prevented and alerts cannot become an attack channel. Especially with MFA push notifications, limit attempts and notification rates to mitigate *MFA fatigue*.

## 9. Protecting password KDF CPU and RAM

Rate limiting and password hashing are directly coupled. Each Argon2id or scrypt verification can allocate substantial memory, while bcrypt/PBKDF2 consume significant CPU. Even if a policy of "ten attempts per account" sounds restrictive, an attacker can send requests for **thousands of distinct identifiers** and saturate the server with KDF work unless source and global limits exist.

Suppose each Argon2id call uses roughly **64 MiB** of working memory; **100 concurrent verifications** can require:

```text
100 × 64 MiB = 6,400 MiB ≈ 6.25 GiB
```

This excludes the web server, runtime memory, connection pools, and deployment overhead. **This is an illustrative calculation**, not a real RAM measurement or optimal threshold.

In addition to keyed rate limits, you need:

1. **KDF concurrency caps:** semaphores/worker pools matched to CPU/RAM; never spawn verification tasks directly 1:1 with incoming HTTP requests.
2. **Bounded queues and backpressure:** when resources are saturated, reject or defer cleanly; never let unbounded queues accumulate requests, passwords, and connections.
3. **Accounting for all KDF work types:** signup, password change/reset, dummy verifier checks, and login all invoke the KDF; control all of them.
4. **Capping verifier costs:** check algorithm, version, memory/time/iterations before calling the library; malformed data can exhaust resources.
5. **Concurrent load benchmarking:** measure p50/p95/p99, CPU, peak RAM, timeouts, OOMs, queue depth, and spillover impact on other APIs.
6. **Monitoring thresholds and capacity:** scaling legitimate throughput may require additional instances, provided distributed limiters enforce consistent global policies.

Never "fix" overload by switching to single-round `SHA-256(password)` or unvettedly lowering work factors: doing so weakens protection if verifiers are copied and cracked offline. Rate-limiting adjustments and capacity planning must accompany a sound password hashing policy.

## 10. Preventing user enumeration and response leaks

An API can reveal whether an account exists without explicitly saying "this email is registered." For example:

```text
Non-existent identifier:
  HTTP 401 immediately after 5 ms

Existing identifier:
  HTTP 401 after running KDF ~150 ms

Existing identifier hitting limit:
  HTTP 429 with message "Account locked"
```

This is an **illustrative example** of messaging and timing discrepancies, not a benchmark result. If account-based limiters exist only for real accounts, `429` responses worsen enumeration.

Defensive principles:

- **Make authentication failure responses generic**, avoiding distinctions between "no account," "wrong password," or "legacy record."
- **Apply pre-auth identifier limits to non-existent identifiers too**, rather than initializing counters only for real `account_id`s.
- For some flows, **dummy password verification** may reduce timing disparities; dummy verifiers must be precomputed, valid, follow measurable policies, and respect the same concurrency/rate limits as real verifications.
- **Never claim the entire API is constant-time:** DB, network, queues, caches, and mixed legacy algorithms/costs can still create gaps. Empirical testing is required.
- HTTP `429 Too Many Requests` can be appropriate for throttling, optionally with `Retry-After` if policy permits; however, status/headers must never vary based on **account existence**. APIs may also choose generic responses aligned with UX and threat model.
- Never return per-account failure counters, algorithm/hash names, or KDF execution details in responses.

Rate limiting does not automatically prevent enumeration; implemented poorly, it can **introduce an extra information disclosure channel**.

## 11. MFA, password spraying, and credential stuffing

Rate limiting is only one layer in defending against **credential attacks**:

- **Password spraying:** each account receives only a few guesses, so per-account limiters rarely catch it. Track **shared failure patterns across many identifiers**, source/tenant signals, and time windows, while avoiding excessive personal data collection.
- **Credential stuffing:** passwords may be **correct on the first try**. Limiting only **failures** is therefore insufficient; enforce admission control on all requests, MFA, anomalous login detection, and breached-password checks per policy.
- **Distributed brute force:** rotating many IPs bypasses per-IP limits; per-identifier/tenant limits and coordinated-behavior detection are essential complements.
- **MFA/OTP guessing:** enforce separate rate limits on the second factor, capping attempts and token lifetimes; a correct password alone must never mint a session when MFA is required.

Illustrative defense flow by attack type:

```mermaid
flowchart TB
    A[Abnormal login activity] --> B{Dominant pattern?}
    B -->|Many attempts on one identifier| C[Per-identifier + source + backoff]
    B -->|One password across many accounts| D[Source/tenant signals + spraying detection]
    B -->|Leaked credential pairs| E[Admit all requests + MFA + risk signals]
    B -->|High concurrency requests| F[Global KDF concurrency + queue limits]
    C --> G[Adjust challenge/monitoring]
    D --> G
    E --> G
    F --> G
```

**Do not rely solely on CAPTCHAs.** CAPTCHAs can raise automation costs under certain conditions, but they do not replace limiters, MFA, strong unique passwords, or data protection. Evaluate accessibility and impact on legitimate users before making them mandatory.

## 12. Logging, monitoring, and data-driven tuning

To know whether rate limiting is effective or hurting real users, measure **both rejected traffic and the impact on legitimate requests**.

| Metric | Question |
| --- | --- |
| Attempts/s by source, pseudonymized identifier, and total | Are there abnormal bursts or distributions? |
| Accepted/denied per limiter layer | Which layers are blocking, and which have little effect? |
| Legitimate user throttle rate | Are thresholds causing false positives due to NAT, large tenants, or mobile networks? |
| Password mismatch, success, and MFA failure | Are wrong passwords separated from second-factor failures? |
| Verify and end-to-end login p50/p95/p99 | Is load/KDF degrading SLOs? |
| CPU, RAM, concurrent KDF, queue length, and timeouts | Are there signs of overload or denial of service? |
| Redis/rate-limit service errors, latency, and failover | Is the limiter operating consistently across nodes? |
| Successful logins after challenge/backoff | Is policy causing excessive friction for real people? |

**Never log plaintext passwords, full password verifiers, OTPs, session tokens, or peppers.** Avoid logging guessed usernames/emails where broad access exists. Monitoring data requires retention limits, access controls, proper pseudonymization, and botnet-detection mechanisms that do not create a new store of sensitive login data.

When seeing a spike in `429`s, never assume all of it is an attack. An ISP may have changed NAT routing, a misconfigured reverse proxy may be collapsing everyone onto one IP, or a client bug may cause a retry loop. Cross-check legitimate throughput, MFA/pass rates, IP attribution, and infrastructure errors before changing thresholds.

## 13. Design scenarios

### Scenario A — Blocking solely by IP

A university has thousands of users behind a single NAT IP. A policy limiting 10 logins/min/IP rejects many students even when they enter the right password.

**Analysis:** per-IP is one layer, but the threshold is too low or lacks segmentation. Measure real traffic, add per-identifier/tenant/risk layers, and verify trusted IP extraction; do not strip source limits entirely.

### Scenario B — Locking accounts after five failures

An adversary deliberately submits five wrong passwords to an employee's account every day, keeping them continually locked out.

**Analysis:** this is targeted lockout denial-of-service. Consider source limits, risk-based backoff, step-up challenges, reasonable lockout durations, and safe recovery; never grant outsiders unbounded control over account availability.

### Scenario C — Password spraying across many usernames

One origin sends one common password to thousands of usernames; each name is tried only once.

**Analysis:** per-identifier limiters barely trigger. You need source/tenant/cluster-wide layers and signals detecting many distinct identifiers probed. Never treat low failure counts per account as proof of safety.

### Scenario D — Credential stuffing with valid passwords

Bots use email/password pairs leaked from another service. Some attempts succeed on the first try.

**Analysis:** counting failures alone is insufficient. Admission control must apply to **every request**, combined with MFA, anomalous login checks, and breached-password policies.

### Scenario E — Redis counters drifting

Nodes call `GET` then `SET` to increment counters. Under high concurrency, many attempts go uncounted.

**Analysis:** use atomic updates (`INCR` + TTL in Lua/scripts or vetted libraries), test cross-node consistency, and define Redis failure handling clearly.

### Scenario F — Memory-hard KDF overloaded

The system uses Argon2id with high memory cost. An attacker sends hundreds of requests per second across many IPs and usernames.

**Analysis:** per-account limits are bypassed because every request uses a different identifier. Add source/global limits, KDF worker/queue caps, and RAM monitoring—never fall back to single-round SHA-256.

### Scenario G — Correct password, repeated MFA failures

The application immediately clears all limiters once the password matches, even though the caller has not passed OTP verification.

**Analysis:** if the password is already leaked, attackers can exploit this to keep guessing MFA. Enforce independent limiters for OTP/push and only decay/clear certain counters after sufficient authentication assurance.

### Scenario H — 429 appears only for existing emails

The application maintains counters only for real accounts and returns `429 Account locked`, while non-existent emails always return `401`.

**Analysis:** the response leaks account state. Design pre-auth identifier limiters covering non-existent inputs and ensure public responses do not hinge on account existence.

## 14. Implementation and testing checklist

| Check | Expected outcome |
| --- | --- |
| Are online and offline guessing distinguished? | Rate limiting protects the API; password hashing defends exposed verifiers |
| Are requests controlled before the KDF? | Reduces CPU/RAM exhaustion rather than counting only after verification |
| Are multiple layers (source/identifier/global) present? | Mitigates brute force, spraying, credential stuffing, and bursts |
| Is the true client IP extracted from trusted proxies? | Cannot spoof `X-Forwarded-For` to bypass limiters |
| Does the per-identifier limiter apply to non-existent accounts? | Avoids responses revealing account existence |
| Are email keys pseudonymized and cardinality-bounded? | No plaintext identifier store or unbounded key growth |
| Are distributed counters atomic? | No lost updates under concurrent requests/nodes |
| Are TTLs, Redis monitoring, and dependency outage plans in place? | Limiter outages do not open unbounded KDF execution |
| Are permanent or attacker-triggered lockouts avoided? | Backoff/step-up/recovery mechanisms and false-positive checks exist |
| Are limiters applied to MFA and signup/reset? | A correct password doesn't automatically mint a session; OTPs aren't infinitely guessable |
| Are concurrent KDFs and queues capped? | Preserves CPU/RAM budgets without unbounded request admission |
| Do responses and timing avoid leaking accounts? | Generic messages, tested for enumeration |
| Is real-user impact measured? | Legitimate throttle rate, SLOs, and accessibility are tracked |
| Are password/verifier/OTP logs blocked? | Telemetry holds only controlled metadata and signals |

### Suggested concrete test cases

```text
1. Single IP sends burst > capacity           -> excess requests blocked before KDF
2. Single identifier from many IPs            -> identifier limiter still engages
3. Many identifiers from one IP               -> source limiter detects spraying
4. Requests spread across multiple instances  -> shared counts, not reset per node
5. High concurrency on one key                -> atomic increments, no lost counts
6. Existing vs. non-existent account          -> no obvious leak via limiter responses
7. Legitimate users behind crowded NAT        -> false positives measured/tuned
8. Weird characters or very long usernames    -> input normalized/bounded before key creation
9. Endless distinct identifiers probed        -> source/global limits protect Redis and KDF
10. Redis unavailable                         -> designed fallback/deny policy takes effect
11. Correct password but wrong MFA            -> no session issued; MFA limit stays active
12. Concurrent KDF spike                      -> queue/backpressure engages, no OOM
13. Abnormal verifier cost                    -> rejected before running KDF
14. Blocked request                           -> expensive password hash is never run
15. Wrong password on real account            -> generic failure, risk updated
16. User completes MFA                        -> session issued, counters updated per policy
```

## 15. Design pitfalls to avoid

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Limiting only after running password hashes | Requests still burn KDF, easy overload | Pre-KDF admission control |
| Limiting by IP only | NAT causes false positives; botnets evade | Combine source, identifier, tenant, global |
| Limiting by real accounts only | Easy enumeration and spraying | Limit attempted identifiers including non-existent accounts |
| Counting only wrong passwords | Credential stuffing with valid passwords bypasses | Admission for all requests; MFA/risk signals |
| Hard-locking accounts too aggressively | Outsiders cause DoS via wrong passwords | Backoff, challenges, recovery, impact tracking |
| Trusting all `X-Forwarded-For` hops | Clients spoof IPs to evade limits | Trusted proxy configuration |
| Using per-node in-memory counters | Bypass limits by hitting different nodes | Shared limiter or distributed coordination |
| Non-atomic `GET`/`SET` | Lost updates at high concurrency | Atomic updates / full-window scripts |
| Letting clients set cost or keys | Limiter bypass or resource exhaustion | Server-enforced policies |
| Dropping rate limits whenever Redis errors | Opens login DoS vector | Controlled fallback/deny, alerts |
| Clearing all risk state on password match | Enables MFA guessing/suspicious activity | Tie resets to full auth state |
| Logging full usernames, passwords, verifiers | Data leak enabling offline cracking | Minimal telemetry, pseudonymization, access control |
| Relying on CAPTCHA as sole defense | Bots still probe, users face friction | Limiters, MFA, abuse detection, password KDF |

## 16. Key takeaways

- **Login rate limiting slows password guessing through the API; it does not directly stop offline guessing** against exposed password verifiers. Pair it with proper Argon2id/scrypt/bcrypt/PBKDF2, unique salts, and credential protection.
- **Enforce limits before running expensive KDFs.** After verification, record wrong passwords and risk signals to drive step-up/MFA; never count failures alone.
- **Never rely on a single key.** Combine trusted IP/prefix, attempted identifier, tenant/global, concurrent KDF caps, and separate limits for MFA/reset.
- **Token buckets, sliding windows, and fixed windows have distinct trade-offs.** Across multiple nodes, require atomic operations and clear TTL/failover behavior.
- **Prevent account enumeration and targeted lockouts.** Rate-limit non-existent identifiers too, keep responses generic, and avoid prolonged lockouts triggered by attackers intentionally failing logins.
- **Monitor both security and user experience.** Track false positives, p95/p99, resources, Redis/limiter errors, MFA, and legitimate user success to tune policies with evidence.

### References

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): brute-force resistance, generic error responses, MFA, and auth flow protection.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): identifying credential stuffing, layered defenses, and bot detection.
- [OWASP — Blocking Brute Force Attacks](https://owasp.org/www-community/controls/Blocking_Brute_Force_Attacks): account lockout risks, source limits, and usability balance.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, work factors, and offline guessing defense.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): online guessing resistance, password verifiers, and session/auth requirements.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` and `Retry-After` semantics.
