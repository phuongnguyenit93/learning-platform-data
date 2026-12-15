# Attempt Limiting: Designing Secure Rate Limiting for Login

## 1. Why Limit Authentication Attempts?

Suppose a service stores passwords using **Argon2id** with a unique random salt and properly tuned CPU/RAM cost. This helps slow down an attacker who has a copy of the database and wants to perform **offline guessing**. However, an attacker can still continuously send `POST /login` requests to test passwords, or use email–password pairs leaked elsewhere. Every request can force the server to execute an expensive password hash verification.

**Rate limiting** is a mechanism that sets a **budget on how many times an action can be performed within a time window or at a defined rate**. For login, limiting attempts aims to reduce brute force, password spraying, credential stuffing, account harassment, and CPU/RAM exhaustion caused by password verification.

The lesson **"Attempt Limiting"** belongs to the **Rate limiting** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The goal is to coordinate:

1. **Password hashing** using Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate salts and work factors to resist offline password guessing.
2. **Online attempt limiting** across multiple dimensions to prevent bots from calling APIs without restriction.
3. **MFA, additional verification, session protection, and reset controls** when risk signals appear.
4. **Account enumeration and lockout DoS prevention** so legitimate users are not easily blocked.
5. **Load measurement, distributed system operation, and behavioral testing** instead of picking an arbitrary fixed threshold.

**Key takeaway:** You cannot simply add a rule like "lock the account after 5 wrong passwords" and consider login secure. A good limiting policy must account for **account, source, global system capacity, time window, KDF cost, and impact on legitimate users**.

## 2. Threat Model: What Do Attackers Try?

| Technique | Characteristic Behavior | Why Multi-Dimensional Limiting Is Required |
| --- | --- | --- |
| **Single-account brute force** | One identifier is tested with many passwords | Per-account counters are useful; IPs may rotate continuously |
| **Password spraying** | A few common passwords are tried across many identifiers | Each account receives few failures, so per-account thresholds are easily evaded |
| **Credential stuffing** | Testing account/password pairs leaked from other breaches | May produce valid attempts; counting only wrong passwords is not enough |
| **Distributed low-and-slow** | Many sources, each making very few attempts spaced far apart | Per-IP limits or short windows miss the overall campaign |
| **Account lockout DoS** | Adversaries intentionally enter wrong passwords to lock a victim's account | Indefinite hard lockouts turn a safety control into a harassment tool |
| **KDF exhaustion** | Sending a high volume of password verification requests | Argon2id/scrypt consume RAM; bcrypt/PBKDF2 consume CPU |
| **MFA / recovery code guessing** | Guessing short OTPs or recovery tokens | OTPs have lower entropy than strong reset tokens; require a separate attempt budget |
| **Shared-IP attacks** | Bot traffic mixed with real users behind NAT/VPN/corporate networks | Blocking an entire IP causes false positives and loss of access |

Distinguish the two environments:

```text
Offline:
  The attacker obtains password hash + salt + cost from the database.
  They test candidates on their own hardware without calling the service's API.
  Primary defenses: hard-to-guess passwords + strong KDF + unique salt + appropriate cost.

Online:
  The attacker sends /login, /mfa/verify, and /password-reset requests.
  The service sees and can limit traffic / attempts.
  Primary defenses: multi-layered rate limits + MFA + abuse detection.
```

**Rate limiting does not make a raw SHA-256 hash a safe way to store passwords.** If the database is breached, attackers do not have to obey API limits. Conversely, strong password hashes do not stop bots from overwhelming the login API itself.

## 3. "An Attempt" Must Be Defined Precisely

Before choosing thresholds, decide what an **attempt** is:

- **Received request:** Counted before executing the password KDF, even for an invalid identifier, to protect capacity.
- **Failed password verification:** Used for detecting brute force by account or source.
- **Successful password verification:** Could still be credential stuffing; MFA is not necessarily complete yet.
- **Failed MFA verification:** Has a separate budget, usually stricter because codes are short.
- **Failed reset/recovery token:** Needs different limits from password login.
- **Completed login:** Only when all required authentication steps have succeeded.

In a multi-server architecture, a request may be retried via a gateway, an event may be delivered twice, or results may arrive out of order. **Counters used to block requests before running the KDF must be updated atomically and promptly**, not recomputed solely from a slow analytics pipeline.

### 3.1. Pre-Verify and Post-Verify Counters Serve Different Roles

| Counter | When Updated? | Purpose |
| --- | --- | --- |
| **Admission counter** | Before the password KDF, when requesting processing budget | Protect the server and cap total verification attempts |
| **Failure counter** | After a failed verification | Detection, alerting, and policy adjustment |
| **MFA failure counter** | When a code/challenge is rejected | Limit guessing of short secrets and prevent replay |
| **Source/tenant/global counter** | Before or at the admission decision | Catch spraying and bot activity, and protect system-wide capacity |

Do not limit **solely** on the "wrong password" outcome. Bots can send requests that impose KDF load before the system knows whether the password is right or wrong; credential stuffing can also contain many valid credential pairs.

## 4. Which Keys Should You Limit By?

A rate-limit key determines **which requests share a budget**. Choosing the wrong key leads to bypasses or locking out innocent users.

| Limiting Dimension | Key Example | Pros | Pitfalls |
| --- | --- | --- | --- |
| **Login identifier** | Normalized identifier or its HMAC key | Blocks multiple IPs attacking the same account | Adversaries can intentionally exhaust a victim's budget |
| **Source IP** | Real IP provided by a trusted proxy | Blocks concentrated bot traffic | NAT/CGNAT/VPN; rotating IPs or changing IPv6 addresses |
| **Network prefix / ASN** | Network prefix or controlled source label | Identifies campaigns rotating nearby IPs | May cover many innocent users |
| **Identifier + source pair** | `account_key + source_key` | Captures repeated behavior from one source on one account | Misses one source trying thousands of different accounts |
| **Device / pre-auth session** | Device cookie or verified bot signal | Reduces false positives for familiar users | Easy to spoof or clear; invasive fingerprinting poses privacy risks |
| **Tenant / organization** | Internal tenant ID | Detects traffic spikes targeting one organization | Large tenants have legitimate peak hours |
| **Service-wide** | `auth:global` and KDF capacity limit | Prevents exceeding cluster verification capacity | Must be sized to capacity and prevent one source from starving the budget |

### 4.1. Never Trust Client-Supplied IPs

If the application sits behind a reverse proxy/CDN, the source IP may be forwarded via `X-Forwarded-For` or an infrastructure-provided header. **Do not trust headers sent by external requests.** Only extract the IP resolved through a trusted proxy chain, with the exact hop count configured and spoofed headers stripped at the edge.

For IPv6, a single device may use multiple addresses that rotate over time; consider limiting by an appropriate prefix for your infrastructure, but avoid aggregating too broadly and impacting legitimate users.

### 4.2. Non-Existent Identifiers Must Still Be Handled Consistently

If counters are only created for emails that **have an account**, the response or rejection timing can leak which emails exist. Create rate-limit keys **for every normalized identifier**, including non-existent ones, under a consistent policy.

When you do not want to store plaintext emails in Redis/metrics, you can use HMAC with a **dedicated key for rate limiting**:

```python
import hashlib
import hmac


def identifier_key(normalized_identifier: str, limiter_secret: bytes) -> str:
    # normalized_identifier must be produced using the same identifier rules
    # for both real requests and requests without an account.
    return hmac.new(
        limiter_secret,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
```

The HMAC key must be managed as a secret; **do not reuse the password salt or KDF pepper**. HMAC only avoids storing plaintext identifiers in keys; it **does not turn all logs/IPs into anonymous data**. Furthermore, an attacker can send countless new identifiers to inflate key count; you must add source/global limits, TTLs, and counter-store resource caps.

## 5. Common Rate Limiting Algorithms

No single algorithm is optimal for every system. You must understand accuracy, boundary behavior, and state storage costs.

### 5.1. Fixed Window Counter

Allows at most `L` requests within a `W`-second window. You can use a key `source:window_id` with `window_id = floor(timestamp / W)` or a window starting from the first request.

Example of a **5 attempts/minute** limit:

```text
12:00:55 - 12:00:59: 5 requests admitted
12:01:00 - 12:01:04: 5 more requests admitted

=> Up to 10 requests can occur within ~10 seconds across the minute boundary.
```

Pros: easy to implement, low overhead. Cons: **bursts at window boundaries**, weak control over attempt distribution over continuous time.

### 5.2. Sliding Window

**Sliding log** stores the timestamp of each attempt within the last `W` seconds, removes expired events, and counts. It is more accurate regarding "at most `L` in any `W` seconds" but consumes significant memory and storage operations under high load.

**Sliding window counter** uses adjacent window counters and interpolates based on elapsed time; it is lighter but only an approximation. When handling large-scale attacks, accuracy must be balanced against data cost.

### 5.3. Token Bucket

A "bucket" holds up to `C` tokens and refills at `r` tokens/second; each request consumes one token. Conceptual formula:

```text
available = min(C, previous_tokens + r * elapsed_seconds)

if available >= 1:
    available = available - 1
    allow
else:
    reject_or_delay
```

Token bucket fits cases where **short legitimate bursts** should be allowed while capping the long-term rate. `C` and `r` must be driven by policy; distributed implementations must update tokens and timestamps **atomically**.

### 5.4. Leaky Bucket, Concurrency Limiter, and Backoff

- **Leaky bucket / shaping queue:** Smooths traffic, but the queue must not grow unbounded, especially with memory-heavy KDFs.
- **Semaphore / concurrency limiter:** Caps the number of hash operations running **simultaneously**, which is not equivalent to limiting attempts over a time period.
- **Progressive backoff:** Increases the wait time between attempts when repeated failures are detected; requires a maximum cap and recovery mechanism to avoid lockout DoS.
- **Challenge / step-up:** Requires additional proof when risk rises; do not rely on easily bypassed challenges as the sole defense layer.

| Mechanism | Solves Well | What It Does Not Solve |
| --- | --- | --- |
| Fixed/sliding window | Number of attempts per time interval | May not adequately protect concurrent KDF execution |
| Token bucket | Average rate and controlled bursts | Does not automatically detect distributed spraying |
| Concurrency limit | Instantaneous CPU/RAM protection | A bot can still guess slowly below the concurrency ceiling |
| Backoff/challenge | Slows down or adds friction when suspicious | Easily frustrates or blocks real users if overly aggressive |
| MFA | Prevents full login when only the password is known | Does not reduce KDF cost on the server if inbound requests are unlimited |

## 6. Use a Multi-Layered Policy Instead of One Hard Threshold

The following examples are **illustrative only**, not default values for production:

| Scope | Illustrative Budget | Suggested Response |
| --- | --- | --- |
| One normalized identifier | 8 password verify requests / 15 minutes | Short throttling, monitoring; never permanently lock the account |
| One network source | 40 requests / minute | Slow down or challenge; consider NAT/gateways |
| Account–source pair | 5 requests / 5 minutes | Slow down repeated attempts from the same source |
| One tenant | Scaled by user count and baseline | Alert on spraying campaigns; protect peak hours |
| Auth cluster | QPS budget from real benchmarks | Bounded queue, prevent resource exhaustion |
| One MFA or recovery flow | Stricter, based on code strength and policy | Prevent brute-forcing short codes; one-time semantics |

**These thresholds are not a universal "8 attempts" recommendation.** Base them on legitimate login volume, account types, MFA factors, access needs, hash cost, support capacity, and applicable standards/regulations.

### 6.1. Never Permanently Lock Out Based Solely on Failed Requests

If an attacker knows a victim's email, they can intentionally submit wrong passwords repeatedly to lock the account. That is a **denial of service created by the defense mechanism itself**.

Mitigations:

1. Time-bounded limits with automatic recovery instead of permanent bans.
2. **Multi-dimensional** quotas (account, source, source+account, global load) so everyone behind a shared IP does not suffer the same hard lockout.
3. After valid password verification, require MFA/step-up instead of automatically granting access or blocking indefinitely.
4. Provide legitimate users with a **safe access recovery process** that does not weaken authentication.
5. Monitor false lockouts, especially for students/employees on shared networks and password manager users.

**Do not reset all counters to 0 as soon as a single password succeeds.** An attacker may possess one valid credential pair and use that success to mask a broader guessing campaign. Separate "admission quota," "recent failures," and "campaign risk"; reducing risk requires policy, not just an `if success: reset_all()` branch.

## 7. Where Does Rate Limiting Sit in the Login Flow?

```mermaid
flowchart TD
    A["POST /login over TLS"] --> B["Validate request format and size"]
    B --> C["Resolve source from trusted proxy; normalize identifier"]
    C --> D["Check source, identifier, and global quotas"]
    D --> E{"Admitted?"}
    E -->|No| F["Controlled throttle/reject; emit event"]
    E -->|Yes| G["Acquire bounded KDF concurrency slot"]
    G --> H{"Resources available?"}
    H -->|No| F
    H -->|Yes| I["Look up account, verify historical hash or controlled dummy"]
    I --> J["Update outcome/risk counters"]
    J --> K{"Password valid and account allowed?"}
    K -->|No| L["Generic login failure response"]
    K -->|Yes| M["MFA/step-up and account status checks"]
    M --> N["Rehash if needed, conditional update"]
    N --> O["Issue session only when all auth steps complete"]
```

The flow above is a **logical model**, not copy-pasteable code. In real implementations, the KDF slot must be **released even on verification error or timeout**, using a `finally` block or equivalent. Rehashing also consumes CPU/RAM and must be accounted for in the resource budget. MFA is a separate branch and must never be treated as complete just because password verification succeeded.

### 7.1. Avoid Account Enumeration via Status Codes and Timing

If the service returns `429` only when an email **exists** and `401` when it does not, callers can enumerate accounts. Per-identifier quota policies must apply **consistently to both existing and non-existent identifiers**; public responses must not disclose account state details.

Use `429 Too Many Requests` where throttling semantics fit, optionally with `Retry-After` in non-sensitive contexts; avoid headers or bodies that reveal failure counts, linked account counts, MFA types, or lock status. A generic authentication error may be returned per UI policy if it avoids creating a clear enumeration channel.

### 7.2. Dummy Verification and Timing Side Channels

A "no account found" branch that skips the password KDF can be much faster than an existing-account branch. A precomputed **valid dummy hash** reduces that difference by performing a similar verification, but it causes every request targeting an unknown identifier to **consume KDF resources**.

Therefore, place quotas and concurrency limits **before** dummy verification; never generate a new dummy hash per request. A dummy hash must never be treated as a real account and can never issue a session even if a candidate password happens to match.

## 8. Implementation Example: Atomic Counters in Redis

A common bug in multi-server deployments:

```python
# ANTI-PATTERN: non-atomic GET followed by SET.
count = redis.get(key) or 0
if count < limit:
    redis.set(key, int(count) + 1)
    allow_request()
```

Two concurrent requests can both read `count = 7` and both write `8`, causing the counter to increment only once. If an in-process dictionary is used, each web instance maintains its own counter, allowing bots to distribute requests across instances.

### 8.1. An Illustrative Lua Script for Multi-Dimensional Fixed-Window Quotas

The following example **checks and consumes one unit across three keys simultaneously**, using Redis Lua to avoid races on a single Redis instance. The counter TTL starts on the first admitted request; this is a **first-attempt-anchored fixed window**, not an exact rolling window.

```lua
-- KEYS: account identifier key, network source key, global key
-- ARGV: limit_1, ttl_1_ms, limit_2, ttl_2_ms, limit_3, ttl_3_ms
-- Return {allowed (1/0), index_of_blocking_key, retry_after_ms}

for i = 1, #KEYS do
    local limit = tonumber(ARGV[2 * i - 1])
    local count = tonumber(redis.call("GET", KEYS[i]) or "0")
    if count >= limit then
        local ttl = redis.call("PTTL", KEYS[i])
        return {0, i, math.max(ttl, 0)}
    end
end

-- Only increment if ALL quotas still have budget.
for i = 1, #KEYS do
    local ttl_ms = tonumber(ARGV[2 * i])
    local count = redis.call("INCR", KEYS[i])
    if count == 1 then
        redis.call("PEXPIRE", KEYS[i], ttl_ms)
    end
end

return {1, 0, 0}
```

During quota checks, limits and TTLs must be determined **on the server**—never accept arbitrary `limit`/`ttl` values from the client. Only use Redis instances configured and accessed according to security policy.

Example Python code to invoke the script:

```python
import hashlib
import hmac


def account_limit_label(identifier: str, secret: bytes) -> str:
    # Normalization rules must match registration/login;
    # never automatically lowercase or trim passwords.
    normalized = identifier.strip().casefold()
    return hmac.new(
        secret,
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def reserve_attempt_budget(
    redis_client,
    lua_script: str,
    login_identifier: str,
    source_label: str,
    secret: bytes,
) -> tuple[bool, int]:
    # source_label must be resolved and normalized by a trusted proxy;
    # NEVER take it from a client-supplied X-Forwarded-For header.
    account_key = "rl:auth:acct:" + account_limit_label(
        login_identifier, secret
    )
    network_key = "rl:auth:source:" + source_label
    global_key = "rl:auth:global"

    # Thresholds are strictly illustrative and must be measured/tuned in operations.
    # A short global key TTL protects cluster-wide request rate.
    result = redis_client.eval(
        lua_script,
        3,
        account_key,
        network_key,
        global_key,
        8, 15 * 60 * 1000,      # account: 8 attempts / 15 minutes
        40, 60 * 1000,          # source: 40 attempts / 1 minute
        1200, 1000,             # global: 1200 attempts / 1 second
    )
    allowed, _blocked_index, retry_ms = map(int, result)
    return allowed == 1, retry_ms
```

**Limitations of this example:**

- This is an **educational model**: it lacks Redis connection authentication, `source_label` validation, config schemas, metrics, circuit breakers, timeout handling, and Redis failure policies. Do not copy verbatim into production.
- Ensure all requests go through the **same consistent quota mechanism**. In Redis Cluster, multi-key scripts generally require all keys to reside in the same hash slot; you cannot arbitrarily execute atomically across different slots. When deploying in a cluster, redesign key partitioning or use a rate-limit decision service with appropriate atomicity.
- The script updates **all keys or none** when a quota blocks the request. This prevents inconsistent quota deductions across dimensions, though rejected requests still need monitoring at the gateway to detect bots and curb spam.
- Keys for unknown identifiers can proliferate rapidly; enforce **key count ceilings, TTLs, source limits, and cardinality controls**. Never treat Redis as an infinite store.
- A first-attempt-anchored fixed window can allow bursts near TTL expiration. If a strict limit must hold over **any** sliding window, use an appropriate sliding window algorithm.
- Per-account quotas can be intentionally exhausted by adversaries to hinder the account owner. Use proportional responses, source-based limits, and recovery/challenge mechanisms; never permanently lock out.

### 8.2. Why Not Limit Only in Each Application's Memory?

If four instances handle login and each allows 8 attempts, an attacker can achieve **up to nearly 32 attempts** in the same period if counters are independent and requests are distributed accordingly. When autoscaling triggers, the effective allowed attempts change again.

State used for **enforced admission decisions** must be shared/synchronized across instances with appropriate consistency. Asynchronous log pipelines are useful for detecting campaigns, but **cannot be the sole mechanism** deciding whether a request is allowed to run the KDF right now.

## 9. Limiting Concurrent Password KDF Executions

Requests-per-second/minute rate limits and concurrency limits solve two different problems. A cluster might receive only 200 requests/second, yet if each Argon2id call consumes large RAM, concurrent tasks can still exhaust resources during a spike.

### 9.1. Estimating Memory from Configuration

Suppose Argon2id is configured with `m = 64 MiB` per hash, and the backend allows **32 concurrent hash operations** on one instance. The baseline working memory for the hash tasks alone can approximate:

```text
32 × 64 MiB = 2048 MiB ≈ 2 GiB
```

This is a **rough estimate**, excluding the web server, allocator, runtime, caches, operating system, data copies, or library overhead. Beyond RAM, you must also measure CPU and p95/p99 latency under mixed load.

### 9.2. Account for Both New Hashes and Rehashes

| Operation | When Can It Consume KDF? | Resource Coordination |
| --- | --- | --- |
| Registration | When creating a new password hash | Admission + account creation quota + KDF semaphore |
| Failed login | When verifying the password hash | Pre-verify rate limit and concurrency cap |
| Successful login with legacy hash | Verify **and** rehash at the new cost | Budget for the second hash; conditional update |
| Password change | Verify old password (if required) + create new hash | Sensitive operation quota and KDF control |
| Password reset | Verify reset token + create new password hash | One-time token, expiration, quota, and KDF budget |
| Non-existent account | May run dummy verification | Early limiting so dummy verification cannot cause DoS |

**Do not automatically lower iterations/cost when bots appear.** If the system chose Argon2id/scrypt/bcrypt/PBKDF2 to resist offline guessing, lowering cost during overload can create weak new hashes. Instead, restrict admission, bound queues/concurrency, and scale capacity in a controlled manner.

### 9.3. What If the Quota Backend Fails?

When Redis or the throttling service goes down, neither **fail-open** nor **fail-closed** is universally right for every flow:

- **Unconditional fail-open** can allow bots to make unlimited attempts and exhaust password KDF capacity.
- **Full fail-closed** locks all users out of login, easily causing a severe outage.

The design needs a pre-tested **graceful degradation policy**: edge limits, fallback source/global quotas, a hard KDF concurrency cap, circuit breakers, operational alerts, and recovery procedures. For especially sensitive actions like MFA resets, leaning toward controlled rejection when safe counting/verification is unavailable may be necessary.

## 10. Often-Overlooked Gaps in Related Endpoints

Limiting `POST /login` is necessary, but insufficient for the full account lifecycle.

### 10.1. MFA and Low-Entropy Codes

A six-digit OTP has only one million ideal possibilities. It must carry strict attempt limits, short lifetimes, challenge scoping, and replay controls. Never share the broad password-login quota and allow attackers to guess OTPs repeatedly.

Track attempts **against the specific challenge/account**, not just by IP. An MFA success must follow single-use/window policies so a code cannot be reused improperly.

### 10.2. Password Reset and Account Recovery

- `POST /password-reset/request`: Limit the frequency of **token issuance and email delivery** to prevent spamming or locking out accounts via non-owner requests.
- `POST /password-reset/complete`: CSPRNG tokens should have high entropy, expiration, dedicated purpose, and **atomic single-use** consumption; still limit attempts and load.
- MFA recovery codes: Strictly rate-limited, bound to the account, single-use; prevent recovery paths from becoming an MFA bypass.
- Email changes, MFA device replacement, new authenticator enrollment: Require re-authentication/risk-based step-up; do not treat merely passing a rate limit as sufficient authorization.

### 10.3. SSO/IdP Logins and APIs

If certain accounts authenticate through an external IdP, do not leave an unthrottled "internal password shortcut." Clearly define the responsibilities of the application versus the IdP (throttling, lockout, MFA, sessions).

Machine-to-machine APIs or service accounts have different traffic profiles from user logins; do not blindly apply the exact same thresholds to every credential type. Still, they require appropriate admission control and resource protection.

## 11. Observability, Alerting, and Privacy

A good limiter must inform operators **why a request was rejected** without leaking policy details to attackers.

### 11.1. Recommended Events and Metrics

```text
auth_attempt_received
auth_rate_limit_allowed
auth_rate_limit_denied
auth_password_verify_failed
auth_password_verify_succeeded
auth_mfa_challenge_failed
auth_login_completed
auth_kdf_capacity_rejected
auth_recovery_request_throttled
```

| Metric | How It Is Used |
| --- | --- |
| Throttled requests by rule ID | Detect bot spikes and assess impact |
| Distinct accounts/sources impacted | Distinguish single-account brute force from multi-account spraying |
| Login completion rate after challenge | Estimate friction on legitimate users |
| p50/p95/p99 password verify latency | Track CPU/RAM and KDF queues |
| Concurrent KDFs, queue depth, overload errors | Verify rate limits genuinely protect resources |
| False positive rate, support tickets, retry success | Detect overly aggressive thresholds |
| Limiter backend errors and degraded mode | Confirm fallback controls are working |

Never log **candidate passwords, OTPs, reset tokens, peppers, password hashes, or session cookies**. IPs and identifiers can be personal data; use minimal identifier keys, access controls, TTL/retention policies, and data governance rules.

### 11.2. Shadow Rollout and Tuning

Do not enforce new thresholds across all users without knowing the baseline. You can:

1. **Shadow mode:** Count and simulate decisions without blocking, to understand real traffic.
2. Compare thresholds by time of day, region, tenant, account type, and NAT scenarios.
3. Enable soft throttling or step-up on a small cohort, monitoring errors and UX.
4. Expand once stable, with config rollback ready if false positives spike.
5. Review periodically as user volume, hardware, and attack patterns evolve.

Never rely solely on the count of "blocked requests" as a success metric: a system blocking many real users can have a huge count while still being poorly designed.

## 12. Test Suite for Attempt Limiting

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| RL-01 | One account sends requests below threshold | Admitted for evaluation; password must still verify to proceed |
| RL-02 | One account exceeds threshold within window | Throttled per policy; no permanent lockout |
| RL-03 | Same identifier targeted from multiple IPs | Identifier quota still applies |
| RL-04 | One IP tries many different accounts | Source quota detects campaign; not just per-account |
| RL-05 | Users on corporate/NAT shared IP | Do not block all legitimate users due to crude thresholds |
| RL-06 | Non-existent identifier sent repeatedly | Similar policy applied; no obvious enumeration via error/timing |
| RL-07 | Spoofed IP in `X-Forwarded-For` | Client header untrusted; quota cannot be bypassed |
| RL-08 | Bot rotates IPv6/IPs continuously | Account/global quotas and source grouping remain effective |
| RL-09 | Concurrent requests when exactly one quota slot remains | At most one request acquires the slot where atomicity is required |
| RL-10 | Server scales across multiple instances/autoscale | Quota does not multiply by instance count |
| RL-11 | Requests right at fixed-window boundary | Burst behavior is understood and accepted, or another algorithm is chosen |
| RL-12 | KDF concurrency is full | Bounded reject/queue; no uncontrolled hash execution |
| RL-13 | Limiter backend loses connection | Safe degradation mode activates and alerts fire |
| RL-14 | Correct login after many failed requests | Does not blindly reset all risk signals; MFA/step-up applies if needed |
| RL-15 | Legacy hash requires rehash after login | Verify historical hash, budget KDF for rehash, conditional update |
| RL-16 | Multiple OTP attempts on same challenge | Blocked per MFA budget; no unlimited guessing |
| RL-17 | Mass password reset requests | Email/issuance limited; response does not enumerate accounts |
| RL-18 | Bot generates many unknown usernames | Counter cardinality capped/TTL'd; source/global quotas cannot be evaded |
| RL-19 | Gateway retries or duplicate events | Does not miscount beyond the chosen idempotency policy |
| RL-20 | Legitimate user mistakenly throttled | Safe recovery/challenge path exists and false positives are tracked |

### 12.1. Testing Atomic Fixed-Window Logic

For the Redis Lua example, verify these properties:

```text
Assumptions:
  account limit = 3 per window,
  source/global limits sufficiently wide.

Request 1 -> allow, account count = 1
Request 2 -> allow, account count = 2
Request 3 -> allow, account count = 3
Request 4 -> deny, account count stays = 3

When TTL expires:
  New request -> allow, account count = 1

When 20 requests arrive concurrently at count = 2:
  At most one request is admitted under the account quota,
  all remaining requests are rejected.
```

This tests the **quota correctness** of the example; it does not prove the system stops all bots. Additional tests are needed for Redis Cluster, server clock shifts, TTLs, disconnections, key cardinality, proxy source errors, and concurrent KDF load.

## 13. Case Study: Abusing a "5 Wrong Attempts Locks the Account" Rule

A learning platform sets a rule: any account with 5 wrong password attempts is locked for **24 hours**. The system has no source-based limits and uses only an in-memory counter per web instance. After deployment, three incidents occur:

1. An attacker knows teachers' email addresses and deliberately enters five wrong passwords, blocking them from accessing lectures.
2. A bot tries one common password across 500 accounts—once per account—never triggering the lockout threshold.
3. When more web instances scale up, bots get more attempts because each instance has its own counter; meanwhile, Argon2id requests exhaust RAM during peak hours.

### Analysis

| Issue | Root Cause | Remediation |
| --- | --- | --- |
| Teachers locked out for 24 hours | Hard per-account lockout can be triggered by outsiders | Short time-bounded throttling, multi-dimensional risk, step-up/recovery path |
| Spraying across 500 accounts | Only per-account thresholds exist | Add source, multi-identifier, tenant/global quotas and longer windows |
| Bypass on autoscale | Rate-limit state kept locally per instance | Atomic distributed counters consistent across instances |
| Argon2id RAM exhaustion | No KDF admission/concurrency budget | Bounded semaphore/queue, monitor RAM and p95/p99 |
| Account enumeration risk | Locking or returning distinct codes only for existing accounts | Quotas by normalized identifier for both real and unknown accounts; generic public errors |

### Design Exercise

Propose a new architecture answering:

1. Which limits must apply **before** running Argon2id?
2. How can you track one source trying many accounts without unnecessarily storing plaintext emails?
3. What kind of burst does switching from fixed window to token bucket help address?
4. Why are both time-based quotas and concurrent KDF limits required?
5. What response allows real teachers to recover login access safely when a bot deliberately exhausts their quota?
6. If Redis fails, should all requests always be allowed through or universally rejected? What fallback protections must be designed?
7. If the database is breached, why do rate-limit improvements still fail to replace raising Argon2id cost and enforcing strong password policies?

## 14. Implementation Checklist and Self-Check Questions

- [ ] Distinguish online guessing from offline cracking; never use rate limits instead of a password KDF.
- [ ] Enforce limits by identifier, network source, identifier–source pair, tenant, and global budget where appropriate.
- [ ] Admission counters are checked/updated **atomically** and consistently across instances.
- [ ] Do not use client-supplied IPs from untrusted headers; account for NAT and IPv6.
- [ ] Choose fixed/sliding window or token bucket based on burst needs, accuracy, and cost.
- [ ] Enforce concurrent KDF limits and bounded queues, covering dummy verification and rehashing.
- [ ] Do not permanently lock accounts solely due to repeated failures from unverified actors.
- [ ] Do not leak account existence or MFA status through error codes, content, or obvious timing differences.
- [ ] Design separate MFA/recovery/reset quotas tailored to secret entropy and replay risk.
- [ ] Cap key/counter creation for unknown identifiers to prevent cardinality attacks.
- [ ] Have a defined policy for limiter backend failures, monitoring, and recovery.
- [ ] Logs exclude passwords, OTPs, hashes, peppers, tokens, and session cookies; identifier data has retention and access controls.
- [ ] Measure false positives, p95/p99, CPU/RAM, login completion rate, and impact on real users.
- [ ] Rehash legacy hashes after valid verification using a new salt and cost; never lower cost to cope with bots.

### Self-Check Questions

1. Why does strong Argon2id not stop bots from calling `POST /login`?
2. How does per-account limiting differ from per-IP and global limiting?
3. How can password spraying evade a "5 failures per account" lockout?
4. How can a 24-hour lockout after 5 failures be abused as a DoS vector?
5. Fixed windows exhibit boundary bursts; how do sliding window and token bucket mitigate this differently?
6. Why can a `GET` followed by `SET` counter in Redis fail under concurrent requests?
7. Why can per-server in-memory counters not be used when a system autoscales?
8. Why is a requests-per-second limit insufficient to protect RAM if each Argon2id call uses high memory?
9. Why must quotas apply to **non-existent** identifiers to limit account enumeration?
10. What must be verified when client IPs pass through a reverse proxy and `X-Forwarded-For`?
11. Why should the exact same password login threshold not be used for a 6-digit TOTP code?
12. How should rate limiting coordinate with MFA, session controls, and password recovery?

**Key takeaway:** **Attempt limiting** is a critical **online** defense for login, MFA, and account recovery. A sound design requires **multi-dimensional quotas, appropriate algorithms, atomic distributed counters, KDF CPU/RAM limits, and responses that avoid false lockouts**. It must work alongside MFA, monitoring, session controls, and strong password hashing with **unique salts and benchmarked work factors**, because rate limits cannot stop **offline** guessing against a stolen database copy.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — brute-force prevention, account lockout, generic responses, and multi-factor authentication.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — detecting credential stuffing, password spraying, and anti-automation controls.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — resource controls and overload defense.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, Argon2id, scrypt, bcrypt, and PBKDF2.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — risks of missing authentication attempt limits.
- IETF, [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html) — semantics of `429 Too Many Requests`.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication requirements and guidance, attempt throttling, and authenticator protection (verify against the applicable version).
