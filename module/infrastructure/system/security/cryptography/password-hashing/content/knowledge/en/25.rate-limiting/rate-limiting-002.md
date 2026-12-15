# Per-Account Rate Limiting: Protecting the Login Flow Against Online Guessing

**Chapter:** Rate limiting  
**Topic:** Per-account rate limiting  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords against offline guessing; distinguishing password hashing from encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, work factors, hash upgrades, and login flow protection.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **per-account rate limiting** is, why IP-only limiting is insufficient, and why it **does not stop offline guessing** once a password hash database is breached.
2. Distinguish **online brute force**, **password spraying**, **credential stuffing**, **account enumeration**, and **account-lockout denial of service**.
3. Select account identifier keys, time-window mechanisms, thresholds, responses, and over-limit actions while balancing security against legitimate login availability.
4. Design **distributed, atomically updated** counters applied before the password KDF, coordinated with concurrency limits for Argon2id/scrypt/bcrypt/PBKDF2.
5. Use Python + Redis Lua examples illustrating how to enforce limits across all instances without race conditions.
6. Plan testing, monitoring, incident handling, and protections for related password change, reset, MFA, and recovery flows.

## 1. What Is Per-Account Rate Limiting?

**Per-account rate limiting** is a policy that restricts the rate or number of authentication attempts against **the same account identity**, regardless of how many IP addresses, browsers, devices, or application servers the requests originate from.

Illustrative policy example:

```text
Account A:
  Within a 10-minute window,
  allow at most 8 password attempts.

Requests 1..8 -> admitted for limit check and may proceed to verification
Request 9     -> throttled or challenged with additional controls
```

The numbers **8 attempts and 10 minutes** illustrate the algorithm only and are **not a universal security standard for every system**. Actual thresholds must be chosen based on the attack model, service capacity, user typo rates, required assurance level, and operational policies.

The phrase "per-account" matters because adversaries can guess passwords for **one victim from many different IPs**. If each IP has its own budget, each machine only needs to send a few requests to evade per-source limits; however, a counter bound to the account still sees the total attempts against the victim.

**Rate limiting is not password hashing.** A password KDF makes testing a single candidate harder if hashes are leaked; rate limiting restricts the attempts passing through the **online service**. Both layers must coexist.

## 2. Threat Model: Online vs. Offline

A login application may face multiple password-guessing patterns:

| Attack Type | Target / Method | How Per-Account Rate Limiting Helps |
| --- | --- | --- |
| **Online brute force** | Trying many passwords against one account via the API | Limits the number of guesses the server accepts |
| **Distributed brute force** | Many IPs/proxies targeting a single account | Consolidates attempts into one per-account budget |
| **Password spraying** | Trying a few common passwords across very many accounts | Per-account limits alone may miss this; source/global campaign limits are needed |
| **Credential stuffing** | Testing leaked username/password pairs from other breaches | Slows automation; MFA/passkeys are critical since passwords may already be valid |
| **Account enumeration** | Probing which accounts exist via errors/timing/limits | Responses, lockouts, and key design must minimize leakage |
| **Lockout DoS** | Deliberately entering wrong passwords to lock a victim's account | Recovery paths are needed; avoid easily triggered hard lockouts |
| **Offline guessing** | Adversary downloaded the hash DB and guesses on private hardware | **Cannot control** offline activity |

### Why Isn't Argon2id Enough?

Argon2id, scrypt, bcrypt, and PBKDF2 all have verification cost. Increasing the work factor makes each password guess **more expensive**, which is essential against offline guessing. Yet when adversaries call the API, **the server must also run the KDF** for every admitted request; floods of requests can exhaust the service's own CPU or RAM.

```text
Offline attack:
  DB copy -> adversary runs KDF locally
  => API rate limits do not see this activity

Online attack:
  POST /login -> server reads hash -> runs KDF -> returns match/mismatch
  => account limits, source limits, and KDF concurrency limits apply
```

The storage layer should use unique salts and benchmarked work factors. The login layer must **throttle requests before the KDF**, combining multiple dimensions with MFA/passkeys, automation detection, and session protection.

## 3. Why Is IP-Only Limiting Insufficient?

A policy like "at most 20 requests per IP in 5 minutes" helps stop a single noisy source. However:

- A campaign can use **botnets, residential proxies, IPv6**, or many networks to attack the same account.
- Requests may traverse multiple regions/instances; if IP counters live in each instance's RAM, limits are easily exceeded under load balancing.
- Many legitimate users share one NAT IP (offices, dormitories, mobile carriers); overly strict IP limits harm innocent users together.
- One attacking IP can test **many accounts**, trying each only a few times: a standalone account limit misses broad password spraying.

**Do not rely on IP or account as the sole dimension.** A practical model typically includes:

```text
Per-account limit:     stops multiple sources converging on one account
Per-source limit:      caps sources generating bulk requests
Per-IP+account:        slows down one source targeting one destination
Global/tenant budget:  prevents auth capacity from being consumed broadly
KDF concurrency limit: prevents CPU/RAM exhaustion even when requests are within quota
Risk policy/MFA:       handles compromised credentials and anomalous access
```

These limits complement each other and **do not replace one another**. Choosing thresholds for each also requires factoring in NAT, geography, user support needs, and legitimate request rates.

## 4. Choosing the Right Account Key

Designing the rate-limit key is often harder than incrementing a counter. A system may allow login via email, username, phone number, or alias; the same account can be referenced by multiple input strings.

If raw `login_text` is used directly as the key:

```text
victim@example.test
VICTIM@example.test
account_alias
+84 ...         # if the product supports phone number login

=> multiple buckets can accidentally be created for the same person.
```

Once account lookup succeeds, the rate-limit key **should be based on a stable account ID** verified by the server, so all valid login aliases resolve to the same account.

### Key Resolution Workflow

1. Validate identifier type and length from the request to prevent memory and parser abuse.
2. Apply **the exact canonicalization rules of the identity store**: for email, handle domain or normalization per policy; for username, case sensitivity is dictated by the application.
3. Look up the account through controlled identity lookup.
4. If the account exists: use the **stable internal ID**, not the unnormalized email string.
5. If it does not exist: use an opaque key derived from the normalized login or a throttled unknown-account group, paired with source/global quotas.
6. Store keys/counters with TTLs and avoid writing sensitive identifiers to logs or caches.

**Do not automatically `lower()` or `casefold()` every identifier** if your identity system treats usernames as case-sensitive. Applying generic assumptions about dots or plus-addressing in `@gmail.com` also risks mis-mapping. The authoritative source is **the service's own canonicalization and alias-mapping rules**.

### Do Not Let Lookup Create Account Enumeration

If the policy creates buckets only for existing accounts while exempting non-existent usernames, adversaries can detect the difference via status codes, bodies, timing, or lockout behavior. Design the unknown-account path with **an appropriate equivalent throttling and response behavior**, while preventing attackers from creating unlimited arbitrary keys to fill Redis.

One approach is computing an **opaque HMAC key** of the normalized identifier with a short TTL, paired with source/global quotas. The HMAC key used here is a **counter-identifier protection key**, not the password hashing pepper; manage its lifecycle separately and restrict access.

### Per-Tenant Keys

In multi-tenant systems, the same email may belong to two separate accounts. If the policy scopes accounts per tenant, the key should bind **trusted tenant ID + account ID**. Never accept an arbitrary tenant from client parameters without validating permissions and routing.

Conversely, if a single identity can log in across tenants, an additional **cross-tenant identity quota** may be needed to stop attackers from rotating tenants for extra budget.

## 5. Time-Based Rate Limiting Strategies

### 5.1. Fixed Window Counter

Counts requests within a specific time interval, e.g., every 10 minutes. Pros: simple to implement and low memory usage. Cons: if windows align to fixed clock boundaries, adversaries can send bursts at the **end of one window** and the **start of the next**.

A variant starting the window from the **first attempt** with a key TTL is also simple. It does not align to global hour/minute ticks, though burst risk around key expiration still remains.

### 5.2. Sliding Window Log or Counter

Reviews attempts over a window continuously sliding with current time. A sliding log stores individual attempt timestamps and is more accurate, at higher memory/write cost; a sliding counter approximates using two adjacent buckets.

### 5.3. Token Bucket

An account has `capacity` tokens that refill over time. Each request consumes one token. It allows small bursts while controlling the average rate, making it well-suited when you do not want to abruptly block users after a couple of typos.

```text
capacity = 5
refill   = 1 token every 2 minutes

When full: 5 requests can be admitted in one burst
Once empty: must wait for tokens to refill, per policy
```

The example above is for understanding the model only, **not a recommended configuration**.

### 5.4. Progressive Delay and Lockout Risks

After multiple failures, you can increase delays or require step-up. If each request is delayed via `sleep()` inside a web worker, adversaries can hold thousands of connections open and cause a DoS. It is better to **return a throttled response with `Retry-After` where appropriate**, or route work through a budgeted queue.

Hard-locking an account after a few failed attempts can hand attackers a tool to **lock out other people's accounts**. If lockout is used, enforce a reasonable expiration, safe recovery/step-up, monitoring, and dedicated policies for privileged accounts; never let an adversary keep an account locked indefinitely through continuous requests.

| Mechanism | Pros | Risks / Trade-offs |
| --- | --- | --- |
| Counter + TTL | Simple, easy to distribute | Bursts possible around window boundaries |
| Sliding window | Better boundary-burst control | More complex, higher RAM/storage cost |
| Token bucket | Allows small legitimate bursts, controls average rate | Requires atomic token and timestamp updates |
| Progressive delay | Raises cost of online guessing | Connection-holding delays can cause DoS |
| Hard account lockout | Easy to understand, stops continuous guessing | Adversaries can intentionally lock victims out |
| Risk-based step-up | Adapts to risk signals and MFA | Requires bypass resistance, data protection, and good UX |

## 6. Count Every Attempt or Only Failures?

A key design choice is **when the counter increments**.

**Incrementing only after a wrong password** sounds user-friendly, yet if many requests arrive simultaneously, all of them can pass the check before any KDF returns a failure:

```text
t0: 100 concurrent requests read failed_count = 0
t1: all are permitted to run Argon2id
t2: 100 KDFs hold RAM/CPU simultaneously
t3: counter only increments after verification fails
```

This approach **fails to protect KDF capacity at t1**.

An **admission budget** layer should update **atomically before running the KDF**, counting attempts whose outcome is not yet known. This caps how many verifications are admitted within the window, even under concurrency.

A separate layer can record **failed outcomes** to assess risk, escalate throttling, or trigger MFA. Both counters have distinct purposes:

| Counter | When Incremented | Purpose |
| --- | --- | --- |
| **Attempt/admission counter** | Before running verify, covering both valid and invalid attempts | Prevent bursts and bound KDF budget per window |
| **Failure counter** | After password is confirmed wrong | Detect guessing and trigger step-up policies |
| **Source/global counter** | On request arrival, before KDF | Stop spraying/abuse across multiple accounts |
| **Concurrent KDF gauge/semaphore** | On KDF start/completion | Cap simultaneously running hashes |

If you clear **all** counters right after any successful login, an attacker holding one leaked credential pair can exploit it to obtain fresh guess budgets and erase campaign traces. You may decay or reset the *failure risk* component per policy after sufficiently strong authentication, but **attempt budgets and audit events** should not be arbitrarily wiped.

**Trade-off:** Counting successful logins means a legitimate user logging in repeatedly back-to-back could hit throttling. Address this with appropriate thresholds, session reuse, step-up support, and safe recovery rather than exempting every "valid" login before it can even be verified.

## 7. Where Should the Rate Limit Step Be Placed?

A secure login flow generally follows this sequence:

```mermaid
flowchart TD
    A["POST /login: account identifier + password"] --> B["Validate input size, request body, TLS, and source"]
    B --> C["Source/global abuse gate"]
    C --> D{"Request admitted?"}
    D -->|No| E["Appropriate throttled response"]
    D -->|Yes| F["Canonicalize identifier + identity lookup"]
    F --> G["Account/unknown-identity admission budget, atomic"]
    G --> H{"Budget remaining?"}
    H -->|No| E
    H -->|Yes| I["Validate verifier scheme/cost, cap KDF concurrency"]
    I --> J["Verify password with Argon2id/bcrypt/scrypt/PBKDF2"]
    J --> K{"Password correct?"}
    K -->|No| L["Record failure, generic response, track risk"]
    K -->|Yes| M["MFA / status checks / risk controls"]
    M --> N{"Authentication complete?"}
    N -->|No| L
    N -->|Yes| O["Per policy: rehash and CAS; issue session"]
```

This diagram assumes the request source is trusted after reverse-proxy processing. Never blindly accept `X-Forwarded-For` from Internet clients; only read headers through a proper **trusted proxy configuration**.

### Why Gate Before Identity Lookup?

A randomized username campaign can force repeated database lookups and inflate Redis keys. A source/global gate curbs requests before expensive resources are touched. After lookup, the account budget consolidates all valid aliases into one target.

### Why Gate Before the Password KDF?

KDFs are intentionally expensive to deter offline guessing:

- Argon2id and scrypt consume **memory** and CPU.
- bcrypt and PBKDF2 primarily consume **CPU** based on cost/iterations.
- When hundreds of requests run simultaneously, latency and RAM can spike rapidly.

For example, if one Argon2id call uses roughly **64 MiB** of working memory, 40 concurrent calls require about **2.5 GiB** just for the KDF region, excluding overhead. Per-account rate limiting cannot stop **40 different accounts** verifying at once. Hence, a **service/pool-wide KDF concurrency limit** and independent backpressure are essential.

## 8. Distributed Design: Counters Must Be Shared and Atomic

A system with multiple application instances must not keep counters solely in each instance's RAM, because requests will be routed to other instances to obtain fresh budgets.

```text
                    +---------------------+
Client requests --->| Reverse proxy / LB  |
                    +----------+----------+
                     /         |         \
              Instance A  Instance B  Instance C
                   \         |         /
                    +--------+--------+
                             |
                      Shared limiter
                       (e.g., Redis)
                             |
                       Auth DB / KDF
```

In the shared store, **checking and incrementing the counter** must be atomic:

```text
WRONG (non-atomic check-then-write):
  A: read count = 7, threshold = 8
  B: read count = 7, threshold = 8
  A: write count = 8 -> allow
  B: write count = 8 -> allow
  => both A and B are admitted despite only one slot remaining

RIGHT (atomic reservation):
  A: increment -> 8 -> allow
  B: increment -> 9 -> deny
```

You can use a **Redis Lua script**, dedicated infrastructure rate-limiting features, or transactions with proper atomic guarantees. Do not run `GET` followed by `SET` from application code and assume the load balancer will preserve ordering.

### TTL and Memory Budget

Every key needs a **time-to-live** matching the window/refill mechanism. A 10-minute window must not leave permanent keys behind.

However, attackers can submit millions of distinct login identifiers to generate millions of keys. You must bound:

- Global/regional/tenant and source requests **before creating per-identity keys**.
- Identifier length and normalization.
- Key TTL/memory, eviction strategy, and Redis resources.
- Cardinality in metrics/logs; never attach emails as metric labels.
- Fallback behavior if the store becomes slow or unavailable.

Unplanned eviction can drop counters and hand fresh budgets back to attackers. Monitor **memory pressure, `evicted_keys`, and availability** of the limiter—not just denied request counts.

## 9. Redis Lua Example: Per-Account Attempt Quota

This section illustrates a **counter with a TTL window starting from the first attempt**: each account or unknown identity is admitted at most `limit` times within `window_ms`. It acts as an **admission** layer, counting before the KDF regardless of whether the password was right or wrong.

**Do not treat this script as a complete anti-abuse solution.** It does not handle sliding windows, risk tiers, source/global buckets, distributed KDF concurrency, Redis failover, legacy application flows, or full anti-enumeration.

```lua
-- KEYS[1] = opaque key for the account or non-existent identifier
-- ARGV[1] = window_ms, positive integer
-- ARGV[2] = allowed_attempts, positive integer
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])

if not window_ms or window_ms <= 0 or not limit or limit <= 0 then
    return redis.error_reply("Invalid limiter configuration")
end

-- Script executes atomically inside Redis.
local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end

local remaining_ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0
if count <= limit then
    allowed = 1
end
return {allowed, count, remaining_ttl_ms}
```

### Interpreting the Output

With `limit=8`, attempts 1–8 return `allowed=1`. Attempt 9 returns `allowed=0`; all requests still increment `count`, but **must not run the KDF**. The key expires per its initial TTL; the next request after expiration begins a new window.

Here, **rejected attempts do not extend the TTL**, preventing an indefinite lockout caused by an attacker continuously sending requests. However, that also allows retrying once the TTL ends, so the system may need multi-window risk detection or a token bucket alongside it.

An operational edge case to handle is if Redis holds a key with **a count but a missing TTL** (due to corrupted data/restore/bugs): production apps must detect `PTTL=-1` so a key never blocks an account indefinitely. The example stays concise; real deployments should handle this state safely and trigger alerts.

## 10. Python Example: Opaque HMAC Keys and Invoking Lua Before KDF

The snippet below illustrates how a service calls the limiter. The `limiter_key_secret` parameter is a **dedicated key for the rate-limit service**, configured securely; do not store it alongside password hashes and do not reuse it as a default pepper.

```python
import hashlib
import hmac

# Uses redis-py:
# python -m pip install redis
# The Redis client is a redis.Redis object initialized with
# the deployment environment's TLS/credentials/config.

WINDOW_MS = 10 * 60 * 1000  # 10 minutes, illustrative ONLY.
MAX_ATTEMPTS = 8            # Illustrative ONLY, not a general recommendation.

LUA_RESERVE_ATTEMPT = """
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not window_ms or window_ms <= 0 or not limit or limit <= 0 then
    return redis.error_reply("Invalid limiter configuration")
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
"""

def opaque_account_budget_key(
    *,
    resolved_account_id: str | None,
    normalized_login: str,
    limiter_key_secret: bytes,
    tenant_id: str,
) -> str:
    # normalized_login must come from authoritative canonicalization + lookup;
    # never blindly lower/casefold all usernames.
    if resolved_account_id is not None:
        subject = "account:" + resolved_account_id
    else:
        subject = "unknown:" + normalized_login

    # Reject oversized input before building key and writing to Redis.
    if len(subject.encode("utf-8")) > 512:
        raise ValueError("Identity input too long")

    # Domain separator delimiting components.
    tenant_bytes = tenant_id.encode("utf-8")
    subject_bytes = subject.encode("utf-8")
    if not (1 <= len(tenant_bytes) <= 65535):
        raise ValueError("Invalid tenant ID")

    payload = (
        b"auth-rate-account:v1:"
        + len(tenant_bytes).to_bytes(2, "big")
        + tenant_bytes
        + subject_bytes
    )
    tag = hmac.new(
        limiter_key_secret, payload, hashlib.sha256
    ).hexdigest()
    return "auth:rl:account:v1:" + tag

def reserve_account_attempt(redis_client, budget_key: str) -> tuple[bool, int]:
    result = redis_client.eval(
        LUA_RESERVE_ATTEMPT, 1, budget_key,
        WINDOW_MS, MAX_ATTEMPTS
    )
    allowed, count, ttl_ms = map(int, result)

    if ttl_ms < 0:
        # Record missing TTL / unexpectedly expired:
        # never permit KDF execution using an untrusted counter.
        # Report infrastructure error and apply service fail-safe policy.
        raise RuntimeError("Limiter state inconsistent")

    # count is for internal telemetry only; never send raw count to clients.
    return allowed == 1, max(0, ttl_ms)
```

Conceptual login flow usage example:

```python
def login_handler(login_name: str, password: str, dependencies):
    # 1. Validate size and enforce source/global gates before lookup.
    dependencies.validate_request(login_name, password)
    dependencies.enforce_source_and_global_limits()

    # 2. System-defined identity lookup and canonicalization.
    resolved = dependencies.lookup_identity(login_name)
    normalized = dependencies.canonicalize_login(login_name)

    budget_key = opaque_account_budget_key(
        resolved_account_id=resolved.account_id if resolved else None,
        normalized_login=normalized,
        limiter_key_secret=dependencies.limiter_key_secret,
        tenant_id=dependencies.trusted_tenant_id,
    )

    # 3. Atomic reservation before password KDF.
    # Redis errors must follow an explicit fail-safe policy, never allow unlimited attempts.
    allowed, retry_ms = reserve_account_attempt(
        dependencies.redis, budget_key
    )
    if not allowed:
        return dependencies.generic_throttled_response(retry_ms)

    # 4. Cap KDF concurrency and validate verifier cost.
    # Unknown-account branch must enforce anti-enumeration policy.
    verified = dependencies.verify_under_kdf_budget(
        resolved, password
    )
    if not verified:
        dependencies.record_failed_attempt(resolved)
        return dependencies.generic_auth_failure()

    # 5. A valid password does not mean MFA is complete.
    return dependencies.continue_mfa_and_risk_checks(resolved)
```

**`dependencies.*` functions are pseudocode** and do not exist in the Redis library. The goal is to clarify the order **throttle → lookup → reserve → KDF → MFA**, not to provide a production-ready HTTP server to copy verbatim.

### Gaps Remaining in the Example

- Requires a **source/global gate** backed by a distributed store or equivalent before creating unknown-account keys.
- Needs **account resolution across all aliases** and consistent canonicalization rules.
- For unknown-account keys, cap key creation to prevent **Redis memory exhaustion**.
- Requires an independent **KDF concurrency/semaphore**, not just per-account limits.
- Handle `PTTL=-1/-2`, Redis reconnect, failover, timeouts, and key eviction under a fail-safe policy.
- Choose unknown-account responses and timing so they do not create an easily exploitable enumeration channel.
- In Redis Cluster, multi-key scripts must obey slot constraints; the example uses only **one key** per call.
- `WINDOW_MS` and `MAX_ATTEMPTS` are illustrative only; test, benchmark, and approve before production.
- Do not log HMAC keys, emails, or raw logins in metric labels or broadly distributed logs.
- Quota-rejected requests skip the KDF, but may need separate tracking, user explanations, and recovery flows for legitimate users.

### Why Use HMAC for Key Names?

Redis key names can be exposed via backups, telemetry, or operational tooling. If a key name is `auth:rl:victim@example.test`, an operator or secondary system with cache read access can see which accounts are under login attack.

HMAC with a dedicated secret makes keys difficult to map back to an account/email without the secret. However, it **is not a replacement for access control**: Redis still needs TLS, authentication, permissions, and retention controls; the HMAC key also requires secure management/rotation. Rotating the HMAC key resets active budgets, which must be planned during rollout.

## 11. Preventing Account Lockout DoS

A classic flaw of per-account rate limiting is that an adversary **knows the victim's username** and intentionally sends repeated wrong passwords. If the server locks the account for days, the adversary can block the victim from logging in without knowing the password.

Risk mitigation approaches:

1. **Prefer short-term throttling or slowdowns** over permanent lockouts triggered by failed attempts.
2. Consider **strong step-up** under high risk: passkeys, enrolled MFA, or protected recovery flows. Do not rely on CAPTCHA as sole proof of identity.
3. Send/display **security notifications about unusual activity**, while limiting spam and avoiding suspicious links.
4. Distinguish known attack sources from requests coming from trusted sessions/devices, without creating weak exemptions easily spoofed by attackers.
5. Maintain a **secure support/recovery channel** for affected legitimate accounts with independent authorization verification.
6. Enforce multi-dimensional budgets so campaigning sources are throttled before they can lock out many accounts.
7. For privileged accounts, apply stronger authentication and monitoring; avoid default hard-locks that prevent emergency accounts from operating.

**Never expose a public reset or "unlock" solely based on knowing an email.** If an unauthenticated endpoint clears the account-limit counter, adversaries can reset the exact budget blocking them.

Likewise, do not send a password-change link simply because an account was throttled. An account limit reflects **attempt volume**, not proof that the owner requested recovery.

## 12. User Enumeration: Message Content, HTTP Codes, and Timing

A response like "This account is rate-limited after 8 attempts" appearing only for existing usernames reveals that the account is real. Consider:

- For failed logins, use a message that **does not reveal whether the password was wrong or the account does not exist**.
- Avoid response bodies, sizes, or status codes that clearly distinguish non-existent from existing accounts when the threat model requires concealment.
- Do not expose **exact thresholds, failure counts, or victim lock expiration times** in responses if they aid enumeration/abuse.
- Measure latency between the existing-account branch running Argon2id and the unknown branch skipping the KDF.
- If using a dummy hash to narrow timing differences, apply source/global gates and **KDF concurrency limits** first; never run unlimited Argon2id for random usernames just to "equalize timing."
- For HTTP APIs, `429 Too Many Requests` and `Retry-After` can be helpful, but **only when applied consistently per policy**; preserve account-existence privacy rather than leaking account status.

**No single HTTP status formula fits every architecture.** Some services need explicit throttling feedback for legitimate clients, yet must evaluate enumeration risk and ensure responses do not differ exclusively for real accounts. If returning a generic failure for login, still record an internal code like `THROTTLED` for support and observability.

### Timing-Safe Compare Is Not Enough

`hmac.compare_digest` helps reduce content-based leakage when comparing derived keys/tokens, yet the full login flow still includes DB lookup, the rate-limit store, KDF execution, MFA, and session issuance. Timing differences can arise at any step.

You must test **end-to-end**, not just local digest comparison.

## 13. Rate Limits and Password KDFs: Capacity Management

Suppose every well-formed login request runs Argon2id. There are two distinct budgets:

- **Security budget:** How many password guesses may one account attempt within a period?
- **Resource budget:** How many KDFs can run simultaneously without exhausting RAM/CPU or spiking p99 latency?

If Argon2id uses 64 MiB and infrastructure allocates 512 MiB for KDF tasks (purely as an example), naive division shows very few can run simultaneously. In practice, limits must subtract **runtime overhead, DB, caches, safety margins**, and contention slowdown under CPU pressure. Never treat `512/64=8` as an automatic production configuration.

### Capacity Sizing Steps

1. Benchmark hashing and verification **on production-equivalent hardware**, capturing p50/p95/p99 and actual RAM.
2. Load-test login, registration, change, and reset concurrently, as they often share the same worker/CPU pool.
3. Enforce a **bounded semaphore/queue** for password KDFs, not just per-account rate limits.
4. Define **overload behavior**: reject early, return appropriate retry guidance, and never queue requests indefinitely.
5. Track timeouts, queue depth, in-flight KDFs, RSS, CPU, limiter-store errors, and login success rates.
6. Whenever raising work factors, re-evaluate capacity and account quotas. Increasing `m` or `iterations` may require fewer concurrent verifications.

For bcrypt, cost scales roughly as `2^cost`, so each step increases CPU load sharply. PBKDF2 scales CPU with `iterations`. Scrypt and Argon2id also impose RAM budgets. **Rate limits do not replace validating record cost**: tampered hash metadata with an excessive `m` could cause DoS from a single admitted verification.

## 14. How Do Rate Limits Differ for MFA, Reset, and Recovery?

Different authentication paths have **different secret spaces and abuse profiles**:

| Flow | Type of Guessing | Counters / Mechanisms to Consider |
| --- | --- | --- |
| Password login | User password | Account attempts + source/global + KDF concurrency |
| TOTP/OTP verify | Short-lived short code | Account + challenge/session, total attempt cap, replay protection |
| Recovery code | One-time, high-entropy backup code | Account + recovery flow + source, atomic consumption |
| Forgot-password request | Sending reset link or email | Account/contact target + source + anti-mail-bombing/enumeration |
| Reset-token verification | One-time token | Flow/token attempt budget, TTL, atomic consumption |
| Password change | Current password/step-up and new hash creation | Sensitive-action rate limit + KDF budget, CSRF protection |
| Registration | New hash creation, email/challenge | Source/global KDF budget and bulk-signup prevention |

**Do not share a single counter** across all actions if an attack on forgot-password can lock the user out of legitimate login. Scope quotas by `purpose` while maintaining an aggregate **account-wide abuse risk** layer.

Each secret type requires tailored limits. A sufficiently long CSPRNG recovery code does not have the same candidate space as a 6-digit OTP; a password KDF also differs from a 256-bit random token digest.

### Do Not Let Recovery Bypass Quotas

If a victim is throttled and the app allows unthrottled "login via reset email," adversaries can pivot to abusing email and recovery channels. Recovery flows need **independent authentication policies, anti-enumeration, and rate limits**, while still giving falsely locked users a safe way to recover access.

## 15. Limiter Infrastructure Failures: Fail Open or Fail Closed?

Login limits typically live in Redis or a throttling service. What happens if Redis times out?

**Unconditional fail-open** (`limiter unavailable -> allow all`) opens a window for brute force and KDF DoS attacks. **Unconditional fail-closed** (`limiter unavailable -> deny all`) protects quotas but can lock out even legitimate users.

No single rule fits every service. You need an **approved risk policy** and operational playbook:

- For sensitive or high-risk actions, favor **denying authentication if adequate protection is unavailable**.
- You may run a **strict local emergency source/global limiter** and a tight KDF concurrency cap during outages, without equating it to a distributed per-account limit; log the degraded mode and bound its duration.
- Configure monitoring and alerts for Redis timeouts, evictions, abnormal `PTTL` values, script errors, and replication/failover.
- Do not reset all counters whenever an instance restarts.
- During failover, assess consistency and potential loss of recent writes; an atomic Redis Lua script on an active primary **does not mean** absolute consistency across every failover.
- Never dump passwords, raw usernames, or full counter keys into incident logs.

Limiter configuration is part of **authentication security** and must undergo review, rollout/canary, and rollback planning just like authentication code.

## 16. Threshold Policy and UX

Rules like "5 wrong attempts, lock for 15 minutes" sound clear, yet can lock out real users due to typos, unsynced password managers, or adversaries inducing lockouts.

A practical approach is tiered responses:

| Risk Level | Example Signals | Measures |
| --- | --- | --- |
| Low | A few attempts within normal usage | Allow verification, minimal telemetry |
| Moderate | Multiple attempts in window, unfamiliar source | Slow down/throttling, alert if needed |
| High | Many sources attacking one account | Stricter account throttling, step-up/support |
| Broad | One source/campaign targeting thousands of accounts | Source/global controls, bot/spraying analysis |
| Emergency | KDF CPU/RAM or limiter store overloaded | Reject early, backpressure, fallback security mode |

**You do not need to expose every threshold to clients**, yet legitimate users should receive clear messaging and support paths. For example:

> "Unable to process additional login requests right now. Please try again later or use an official verification/recovery option if needed."

If using `Retry-After`, return a policy-appropriate value and avoid leaking sensitive account status through differing responses. Do not turn the error page into an oracle for attackers to check "is the victim locked out yet?"

### Supporting Privileged Accounts

Admin/break-glass accounts require special policies to resist brute force while preserving incident response capability. Controls such as **strong MFA, trusted source restrictions, audited emergency procedures, and dedicated monitoring** matter far more than simply raising lockout counts. Never create a secret username that bypasses all limiters.

## 17. Logging, Metrics, and Campaign Detection

A good limiter emits operational signals without **leaking identifiers or secrets** through monitoring.

| Metric | Meaning |
| --- | --- |
| `auth_attempts_total` | Total authentication requests admitted by endpoint/type |
| `auth_rate_limited_total` | Total requests denied by account/source/global quotas |
| `auth_kdf_inflight` | Number of password KDFs currently executing |
| `auth_kdf_queue_depth` | Number of requests waiting for KDF budget |
| `auth_verify_duration_seconds` | Verification latency distribution by algorithm/work factor |
| `auth_limiter_error_total` | Redis/script/timeout/TTL errors and failovers |
| `auth_limiter_evictions_total` | Keys evicted due to memory pressure |
| `auth_login_failure_total` | Failures categorized internally and rate-limited |
| `auth_password_spray_signals_total` | Campaign signals across multiple accounts |
| `auth_account_recovery_flow_total` | Legitimate and anomalous recovery usage |
| `auth_throttling_false_positive_reports` | Reported UX/support impact |

**Metric labels should have bounded cardinality** such as `dimension=account/source/global`, `algorithm=argon2id/bcrypt`, `outcome=throttled/allowed`, `tenant_tier`, or `region`. Never put email, account ID, detailed IP, password, or full Redis keys into **metric labels**: this leaks PII and causes high cardinality.

Internal security audits may need an account/tenant pseudonym to correlate events, subject to access controls, retention, data protection, and zero logging of passwords or password hashes.

### Signals Worth Watching

- One account receiving failed requests from **many independent sources**.
- One source trying many accounts with **the same few common passwords** (do not log passwords as metrics; detect using privacy-preserving methods).
- Spike in throttled accounts immediately after a config change or deployment.
- A group of accounts locked sequentially by a source showing intentional DoS patterns.
- Frequent Redis TTL loss/evictions causing sudden increases in admitted attempts.
- KDF saturation even though per-account limits are not hit: possible distributed attack across many accounts.

## 18. Per-Account Rate Limiting Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Same account attempts 1 up to threshold | Attempts within quota are admitted |
| Next attempt exceeding threshold | Throttled **before password KDF** |
| Requests within window from multiple IPs | Share the **same** per-account budget |
| Same account via email and username alias | If mapped to same account, share the same counter |
| Two different accounts | Independent account quotas, still subject to source/global limits |
| Non-existent account | Not exempted from limits and does not create obvious enumeration |
| Email/username differing in letter case | Canonicalization matches identity store |
| Oversized username / unusual Unicode | Validated before key creation; no large allocations |
| Two concurrent requests racing for the last slot | Only **one** request is admitted |
| 100 concurrent requests while failure counter is 0 | All 100 KDFs do not bypass the gate together |
| Instances A and B both handle the account | Distributed counter remains consistent |
| Request after TTL expires | New window begins per algorithm |
| Continuously denied requests | Do not extend TTL forever unless required by policy |
| Key has count but lost TTL | Anomalous state detected, alert/fail-safe triggered |
| Redis experiences eviction | Does not silently grant unlimited quota without monitoring/fallbacks |
| Redis timeout/failover | Application executes approved degraded/fail-safe policy |
| Many consecutive successful logins | Policy cannot be bypassed via arbitrary counter resets |
| Account targeted by intentional mass wrong guesses | No permanent lock; safe recovery/step-up available |
| Single IP behind NAT with many users | Source policy does not cause mass false lockouts |
| One source tries 10,000 accounts once each | Source/global policy detects spraying |
| Many distinct accounts running Argon2id concurrently | KDF concurrency/memory budget remains protected |
| Argon2id hash with extreme cost metadata | Rejected before KDF even if account still has quota |
| Failed login for existing vs. non-existent account | Not easily distinguishable via HTTP/timing/throttling |
| Ongoing password change or reset | Quotas stay consistent across flow, session, and credential version |
| OTP/MFA/recovery codes | Have separate quotas and atomic consumption where needed |
| Tenant switch or login alias | Does not introduce unintended bypass |
| Spoofed forwarded IP headers from client | Untrusted unless traversing a trusted proxy |
| Logs and metrics | Exclude passwords, unnecessary raw identifiers, hashes, or secrets |
| Load test with queuing/throttling | p95/p99 and rejection rates stay within operational budgets |
| Post-deploy validation | Config versioning, canary, and controlled rollback |

### Race Condition and Load Testing

Separate two test types:

1. **Correctness/concurrency test:** Send many concurrent simulated requests to a Redis key with a few slots left; count `allowed` results and verify quota is never exceeded.
2. **Capacity/load test:** Measure total concurrent KDFs, RSS/CPU, queue latency, and response times under permitted traffic levels.

A Redis concurrency test **does not by itself prove** the system is immune to DoS. A brief load test **does not prove** quotas hold across failover/restore. Test every layer and document assumptions.

## 19. Common Implementation Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Limiting only by IP | Botnets distribute sources against one account | Combine with per-account limits |
| Limiting only by account | Low-frequency spraying across many accounts slips through | Combine with source/global limits |
| Keying on raw input username | Aliases/casing variations mint fresh budgets | Canonicalize and use account ID |
| Not rate-limiting unknown accounts | Leaks account enumeration and enables lookup abuse | Consistent unknown/source/global budgets |
| Creating unbounded Redis keys for arbitrary usernames | Memory/cardinality DoS | Source gate, input limits, TTL, and memory policy |
| Keeping counters in each instance's RAM | Load balancer multiplies effective quota | Shared store / atomic limit |
| `GET` then `SET` | Races let multiple requests take the last slot | Lua/transaction/atomic limiter |
| Incrementing counter only after failed verify | Concurrent bursts pass before failures are recorded | Admission counter before KDF |
| Resetting all counters on a valid login | Erases abuse traces and creates bypass with one leaked pair | Separate attempt vs. failure risk |
| Permanently locking after 5 failures | Easily abused for lockout DoS | Bounded throttling, step-up/recovery |
| Calling `sleep()` in thousands of HTTP workers | Ties up connections/workers, causing DoS | Reject/backpressure or bounded queue |
| Allowing unlimited concurrent KDFs while accounts have quota | Many accounts still exhaust CPU/RAM | Global KDF concurrency cap |
| Trusting client-sent `X-Forwarded-For` | Spoofed source bypasses rate limit | Trusted proxy configuration |
| Allowing unlimited traffic when Redis fails | Opens brute-force/DoS window during limiter outage | Fail-safe/degraded policy |
| Unmonitored Redis key eviction | Counters vanish, resetting quotas | Alert and tune memory/store |
| Returning account-specific lockout messages | User enumeration | Consistent responses per threat model |
| Putting account/email/IP in Prometheus labels | Leaks PII and causes high cardinality | Use bounded dimension/outcome labels |
| Measuring only average verification time | Hides p99/queue/memory pressure | Benchmark tail latency and load |
| Treating rate limiting as offline brute-force protection | Adversaries do not call the API with a DB dump | Password KDF + salt + password policy |

## 20. Case Study Exercise

A service uses Argon2id for passwords, where each verification consumes significant RAM. The service has 6 instances and users can log in by username or email.

The operations team is evaluating three designs:

- **A:** Each instance keeps an in-memory IP counter; 20 requests/IP per 5 minutes.
- **B:** One Redis counter keyed by **raw email string**, incremented only on wrong password; locks account for 24 hours after 5 failures.
- **C:** **Atomic admission counter by account ID after alias resolution**, source/global budgets before lookup, KDF concurrency cap, failure-risk telemetry, and authenticated recovery.

### Question 1. Why is A easily bypassed?

**Hint:** Requests spread across multiple IPs and 6 unsynchronized instances; one account can receive a very high total request volume even if no single IP/instance exceeds its limit.

### Question 2. What flaws does B have?

**Hint:** Raw emails create duplicate keys across aliases/casing; post-verify counting fails to block concurrent KDF bursts; a 24-hour lockout can be triggered by attackers to lock victims out.

### Question 3. Why does C need both source and account limiters?

**Hint:** Account limiters stop many sources converging on one target; source/global limiters stop campaigns targeting many accounts and protect resources before lookup.

### Question 4. Why increment atomically before the KDF?

**Hint:** If two requests read the same counter before writing, both can be admitted. Atomic reservation guarantees the last slot is allocated once, preventing bursts through the gate.

### Question 5. If 500 requests hit 500 valid accounts once each, does the account limit prevent KDF memory pressure?

**Hint:** No. Every account still has quota, yet 500 concurrent Argon2id calls can exhaust RAM. You need a KDF concurrency and global capacity limit.

### Question 6. If Redis fails, is `catch Exception: return allowed` acceptable?

**Hint:** Unbounded fail-open is unsafe. You need an approved fail-safe/degraded policy, alerts, and a tight KDF cap balancing security and availability.

### Question 7. Why should you not automatically reset the attempt counter after a right password?

**Hint:** The attempt counter bounds server work admitted within a window and detects bursts. Blind resets break that budget, especially if an adversary holds a valid credential pair.

### Question 8. If the password hash database is copied, does the Redis account limiter stop attackers from guessing on their own GPUs?

**Hint:** No. That is offline guessing; proper Argon2id/scrypt/bcrypt/PBKDF2 parameters, unique salts, strong passwords, and database protection are required.

## 21. Self-Check Questions

**1. What attack type does per-account rate limiting primarily mitigate?**  
Primarily repeated online guessing targeting a single account, even when requests come from multiple IPs.

**2. Does per-IP rate limiting replace per-account limiting?**  
No. IPs can rotate/distribute or be shared via NAT. Both dimensions must work together.

**3. Where should the per-account limiter key come from?**  
From a stable account ID verified server-side via identity lookup; unknown accounts require dedicated key policies and source/global guards.

**4. Why avoid using raw email addresses directly as Redis keys?**  
It exposes identifiers in caches/backups and risks creating multiple buckets for aliases/casing variations. Use an HMAC key with a dedicated secret instead.

**5. Why does counting failures only after verification allow bursts?**  
Many concurrent requests can pass the gate before any KDF finishes and logs a failure. Admission must update atomically **before** the KDF.

**6. Is one atomic counter enough to stop DoS on Argon2id?**  
No. Many distinct accounts can still consume excessive RAM simultaneously. KDF concurrency limits and capacity planning are required.

**7. What risk do long hard lockouts introduce?**  
Adversaries can intentionally submit wrong passwords to lock other users' accounts, causing a denial of service.

**8. Why do unknown accounts need rate limiting?**  
To prevent flooding/lookup abuse and keep "only real accounts get limited" from becoming an account enumeration signal.

**9. Are `429` and `Retry-After` always right for every login system?**  
No. UX and enumeration risk must be evaluated; responses must be consistent per policy and avoid exposing sensitive account state.

**10. Do rate limits protect leaked hashes from offline guessing?**  
No. Adversaries test candidates outside the API; the password KDF, salt, and password quality are the core defenses.

## Core Takeaway

**Per-account rate limiting bounds total online password attempts against a single identity, regardless of source IP.** Canonicalize identifiers consistently with the identity store, collapse aliases onto the account ID, enforce an **atomic admission counter before the KDF**, and combine with source/global budgets and a KDF concurrency cap. Avoid permanent lockouts that enable DoS; prevent user enumeration, verify distributed limiter consistency, and handle outages via a fail-safe policy. **Rate limiting does not replace Argon2id/scrypt/bcrypt/PBKDF2, salts, or work factors**, because it cannot stop an adversary with a hash database copy from guessing passwords offline.

## References

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login flows, login throttling, account lockout, MFA, and anti-enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — password spraying, credential stuffing, and layered defenses.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, work factors, and migration.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — resource limits and protecting services from abusive traffic.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication rate-limiting policies, authenticator management, and related controls.
- [Redis documentation — EVAL](https://redis.io/docs/latest/commands/eval/) — atomic Lua script execution and Redis considerations.
- [Redis documentation — INCR](https://redis.io/docs/latest/commands/incr/) — atomic counters and rate-limiting patterns.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — CPU/RAM characteristics of Argon2id in password hashing.
