# Per-IP Rate Limiting in Login Flows and Password Hashing

> **Chapter:** Rate limiting
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from standard encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Design a **per-IP rate-limiting** mechanism for authentication endpoints, extract the true client IP from trusted proxy infrastructure, choose suitable algorithms and parameters, implement atomic counters across multiple instances, handle NAT/IPv6, and combine defenses against brute force, credential stuffing, and password-hasher overload.

## 1. What Is Per-IP Rate Limiting and What Is It For?

**Per-IP rate limiting** is a mechanism that specifies the maximum number of requests—or the maximum number of "allowance units"—a source IP address may consume within a given time window under a throttling algorithm.

For example, an application might set a **sample threshold** of at most 10 login requests per IP in 60 seconds, then return a rate-limited response to subsequent requests. This is an **illustrative example**, not a recommended threshold for all services. Production thresholds must be chosen based on risk level, endpoint type, number of users sharing an IP, traffic patterns, and load measurements.

In systems using password hashing, per-IP rate limiting serves three primary roles:

1. **Reduce online password guessing:** Adversaries cannot send huge numbers of candidate passwords over the API from the same IP without hitting limits.
2. **Reduce credential stuffing:** Caps attempts using email/password pairs obtained from external breaches, though IP-based controls alone cannot stop distributed botnets.
3. **Protect verification resources:** Each Argon2id/scrypt verification can consume significant CPU and RAM. Rejecting requests before running the KDF reduces the risk of login endpoints being abused for denial of service (DoS).

A critical distinction: **per-IP rate limiting does not make password hashes stronger**. If an attacker has already obtained the database containing hashes and salts, they can guess passwords **offline** on their own hardware without sending any requests to the API. To counter that scenario, you still need Argon2id/scrypt or a dedicated password-hashing algorithm with unique salts, appropriate cost parameters, and hard-to-guess passwords.

## 2. An IP Is a Useful Signal, Not a User Identity

An IP address reflects a network egress point along a packet's path; it **does not confirm a specific human or device**.

| Environment | What One IP May Represent | Consequence for Rate Limiting |
| --- | --- | --- |
| Home network | Multiple devices behind a router/NAT. | One user's typos can cause others to hit the shared limit. |
| Schools, offices, coffee shops | Hundreds of people sharing one public IP. | Low thresholds cause false positives and block legitimate logins. |
| Mobile networks using CGNAT | Many subscribers behind the same egress IP. | Can mistakenly lock out a large number of users. |
| VPN or proxy users | Many people sharing an exit node, or one user switching nodes. | An IP is no longer a stable identifier. |
| IPv6 with temporary addresses | One device rotating IPv6 addresses within the same prefix. | Counting per `/128` address can be bypassed by rotating addresses. |
| Distributed botnet | Each IP makes only a few attempts. | Per-IP limits may never trigger despite high aggregate volume. |

**Consequence:** Never build authentication protection solely on "if an IP fails more than N times, ban it permanently." IPs can change or be shared, so enforcement decisions must have **bounded duration, recoverability, and additional signals**.

Distinguish:

- **Rate limiting:** Bounding request counts or resource consumption rates over a time window.
- **Account-based throttling:** Limiting attempts targeting a specific account, regardless of IP.
- **Adaptive risk control:** Adjusting controls based on risk, such as many accounts targeted from one IP, fingerprints, or anomalous signals.
- **WAF/bot mitigation:** Blocking, slowing, or challenging at the edge; does not replace credential protection in the backend.
- **Account lockout:** Temporarily restricting login access to an account; must weigh victim DoS risk and recovery paths.

A sensible combination is typically **per-IP + per-account/identifier + service-wide resource limits**, rather than picking one control and treating protection as complete.

## 3. Extracting the True Client IP: Reverse Proxy Trust Boundaries

Modern applications typically run behind a CDN, load balancer, ingress, or reverse proxy. As a result, **the app's TCP peer address** may be the proxy's IP rather than the user's IP.

Example:

~~~text
Client 203.0.113.10
    |
    v
CDN / WAF (trusted)
    |
    v
Load balancer (trusted)
    |
    v
Application (TCP peer is the load balancer's IP)
~~~

In this topology, proxies may record the source IP in headers like **X-Forwarded-For**, **Forwarded**, or a CDN-specific header. However, those HTTP headers **can be self-asserted by clients** unless normalized and controlled by infrastructure.

### Wrong: Trusting Any `X-Forwarded-For` Header

~~~python
# WRONG when requests can arrive directly from the Internet:
client_ip = request.headers.get("X-Forwarded-For", "").split(",")[0]

if allowed(client_ip):
    verify_password(...)
~~~

An adversary can send:

~~~http
POST /login HTTP/1.1
Host: example.test
X-Forwarded-For: 198.51.100.42
Content-Type: application/json

{"email":"user@example.test","password":"wrong"}
~~~

On the next request, the adversary changes the header to another address. If the backend trusts this header, the adversary can **switch rate-limit bucket keys at will**. IP addresses in examples are documentation addresses, not referring to real individuals.

### Right: The IP Must Come from a Verified Proxy Chain

Principles:

1. **Only permit backend connections from trusted proxies/ingresses** using firewalls, security groups, private networks, or appropriate connection authentication.
2. Configure the proxy at the **trusted edge** to overwrite or sanitize client-spoofed forwarded headers; define how trusted hops are resolved.
3. Have the application read only the **client IP validated and normalized by the framework/proxy**. Never manually pick the first element of `X-Forwarded-For` without an infrastructure contract.
4. Test both the **normal path** and the **CDN-bypass path**: if the backend can be reached directly, a trust-proxy setting can turn into a vulnerability.
5. Maintain the trusted proxy list as infrastructure changes; never casually configure "trust all proxies."

**Conceptual example:** The API gateway resolves the IP address from the source connection and trusted proxy chain, then passes an internal attribute **verified_client_ip** to the authentication middleware. The backend uses this value, not unverified header strings sent by users.

~~~text
untrusted HTTP request
  -> trusted edge: resolve IP, strip untrusted forwarded headers
  -> authenticated ingress
  -> trusted_client_ip (normalized)
  -> rate limiter
  -> password verifier
~~~

Framework documentation typically offers trust-proxy or trusted-hosts/proxies configuration modes. Configure this according to your **actual network topology**, because the same setting may be safe behind a protected proxy yet vulnerable when the backend is exposed directly to the Internet.

## 4. Normalizing IPv4 and IPv6 Addresses Before Keying

The same address can have multiple string representations. For instance, IPv6 has full and compressed forms; some systems also receive **IPv4-mapped IPv6 addresses**. Building buckets directly from unnormalized strings can cause one address to be counted across multiple buckets.

~~~text
Full IPv6 form:       2001:0db8:0000:0000:0000:0000:0000:0001
Compressed IPv6 form: 2001:db8::1

IPv4:                 192.0.2.10
IPv4-mapped IPv6:     ::ffff:192.0.2.10
~~~

The addresses above are documentation-range examples only. Parse with a standard IP library and normalize **before** constructing the rate-limit key.

**For IPv6**, consider how to group addresses:

- **By `/128` address:** Precise to a specific address with minimal cross-address collateral impact; can be evaded if clients easily rotate temporary IPv6 addresses.
- **By prefix such as `/64`:** Curbs address rotation within a subnet, but can mistakenly block multiple users/devices sharing the subnet. Never assume every `/64` represents a single person.
- **Hybrid approach:** Individual IP buckets plus supplementary prefix buckets on appropriate endpoints/risk tiers with distinct thresholds.

**No single IPv6 prefix is optimal for every ISP.** Allocation policies vary across providers, residential networks, and enterprises; measure false-positive rates. Similarly, do not block an entire IPv4 range just because one IP misbehaves unless strong signals and policies justify it.

## 5. Choosing an Algorithm: Fixed Window, Sliding Window, or Token Bucket?

A rate limiter needs an algorithm to determine **when a request is still permitted**.

| Algorithm | Idea | Pros | Cons |
| --- | --- | --- | --- |
| **Fixed window counter** | Counts requests within a fixed window or a TTL interval starting at the first request. | Simple to implement, low memory, fast. | Can allow bursts near the boundary of two windows. |
| **Sliding window log** | Stores timestamps of requests within a rolling lookback period. | Accurately enforces counts across every sliding interval. | High memory and processing cost under high request volume. |
| **Sliding window counter** | Combines adjacent window counters to estimate a sliding window. | Less data than logs, reduces boundary bursts. | Usually an approximation; error margins must be understood. |
| **Token bucket** | Bucket has a max capacity; tokens refill over time; each request takes tokens. | Permits controlled bursts while enforcing a long-term average rate. | Requires atomic state updates, clock handling, and TTL management. |
| **Leaky bucket/GCRA** | Throttles via "theoretical arrival time" or steady outflow. | Smooths pacing well, can keep compact state. | Requires exact understanding of calculations and burst tolerance. |

### Fixed Window and the Boundary Problem

Suppose an illustrative policy is **10 requests/minute** on fixed calendar windows. An adversary can send 10 requests at the end of minute one and 10 more right at the start of minute two. Within a very short span, the server receives nearly 20 requests even though neither calendar window exceeded 10.

~~~text
Window A:   ... 10 requests near second 59
Window B:   10 requests near second 00 ...
              ^ Two adjacent bursts
~~~

Even when using a TTL window starting from the first request, burst potential around expiration still exists. For RAM-intensive endpoints like Argon2id, evaluate **burst/peak concurrency**, not only average request rate.

### Token Bucket

Let:

- **B**: maximum bucket capacity, in tokens;
- **r**: token refill rate per second;
- **q**: tokens required per request;
- **t**: current timestamp; **t₀**: timestamp of the last bucket update.

Tokens available before evaluating the next request:

\[
T_{\mathrm{new}} = \min\bigl(B,\; T_{\mathrm{old}} + r\cdot\max(0,t-t_0)\bigr).
\]

The request is admitted if **T_new ≥ q**, in which case q tokens are deducted. Otherwise, reject or delay per policy; never allow the bucket to go infinitely negative.

**Illustrative example:** capacity 6 tokens, refill 0.1 tokens/second. Up to 6 requests can execute immediately when the bucket is full; afterward, the sustained rate approaches 1 request per 10 seconds per IP. This illustrates traffic shaping, **not a mandatory parameter set** for every login API.

In production, design **atomic** token updates across multiple instances and use a consistent clock.

## 6. Where Does IP Rate Limiting Sit in the Login Flow?

A login endpoint performs multiple steps: looking up the user, reading the PHC hash, verifying Argon2id or bcrypt, checking MFA, and creating a session. **Per-IP rate limiting should run as early as makes sense**, before the expensive hash computation.

~~~mermaid
flowchart TD
    A["HTTPS request /login"] --> B["Edge: resolve client IP from trusted proxy"]
    B --> C["Input/body size limits + IP rate limit"]
    C --> D{"IP bucket allows?"}
    D -- "No" --> E["429 or appropriate throttled response"]
    D -- "Yes" --> F["Per-account / risk limits"]
    F --> G{"Global KDF budget remaining?"}
    G -- "No" --> H["Controlled rejection or bounded queue"]
    G -- "Yes" --> I["Load credential + verify with stored KDF"]
    I --> J{"Password valid?"}
    J -- "No" --> K["Generic error, emit safe metric"]
    J -- "Yes" --> L["MFA, account policy, session"]
~~~

**Ordering notes:**

1. **Bound body size and basic format** before heavy parsing to prevent DoS via huge payloads.
2. **IP limiter** uses the verified IP; never take IPs from user-supplied fields.
3. **Account-based limiter** and risk policies can run next, while avoiding revealing whether an account exists.
4. **Global concurrency limiter/semaphore** keeps simultaneous KDFs within RAM/CPU budgets.
5. Only when admitted, run the **verify** library using the stored algorithm.

Non-existent accounts must be handled carefully to avoid **user enumeration** via messages or timing. Some systems run a dummy hash of similar cost when no user is found, which **increases cost on invalid requests**. That makes IP limiters, account limiters, and concurrency limits even more critical; a dummy hash alone does not make the entire flow constant-time.

**Per-IP rate limiting is not a password-checking mechanism.** Even after a request passes the limiter, the server must still verify using Argon2id/scrypt/bcrypt/PBKDF2 with the record's salt and cost; never switch new accounts to raw `SHA-256(password)` just to cut latency.

## 7. Illustrative Redis Implementation: Atomic Counters with TTL

With multiple servers handling logins, an in-memory counter on **one instance** does not represent total traffic. With 5 independent instances each allowing 10 requests, an adversary can gain far more admissions depending on load-balancer distribution.

A straightforward approach is using **Redis** as a shared store with **atomic** operations. The example below implements a **TTL window starting from the first request**, not a strict sliding window. Each request runs **one Lua script** to prevent a race between `INCR` and `EXPIRE`.

### Lua Script: `INCR` and `PEXPIRE` in One Operation

~~~lua
-- KEYS[1]: bucket key built from a trusted client IP.
-- ARGV[1]: limit > 0; ARGV[2]: window_ms > 0.
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])

if not limit or limit < 1 or not window_ms or window_ms < 1 then
    return redis.error_reply("invalid limiter configuration")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end

local ttl_ms = redis.call("PTTL", KEYS[1])
if ttl_ms < 0 then
    -- Guard against abnormal legacy state: reset TTL so key does not persist forever.
    redis.call("PEXPIRE", KEYS[1], window_ms)
    ttl_ms = window_ms
end

if count <= limit then
    return {1, ttl_ms, count}
end
return {0, ttl_ms, count}
~~~

**Why combine them in one script?** If the app sends separate `INCR` and `EXPIRE` commands, the process could crash after `INCR` before setting a TTL. The key could then persist indefinitely, mis-limiting that IP. A Lua script ensures incrementing and setting TTL happen atomically on a single Redis primary.

**Script limitations:**

- It is **fixed-window-from-first-request**, so it does not fully eliminate bursts around TTL expiration.
- Every request costs one unit; endpoint-specific weighting requires extra logic.
- Results depend on a consistent Redis primary/key group; replication/failover, data loss, or partitions can affect counter accuracy.
- `count` can keep growing under heavy attack within a window; to defend against extreme floods, consider saturating counters and Redis protection limits.
- Never put tokens, passwords, or raw credentials in keys/metrics. IPs can be personal data and require appropriate protection.

### Python: Building Bucket Keys from Normalized IPs

This example uses **redis-py** and an IP resolved as trusted by the API gateway/framework. To avoid storing **plaintext IPs in Redis keys**, it applies HMAC-SHA256 with a secret managed outside Redis.

~~~bash
pip install redis
~~~

~~~python
import hashlib
import hmac
import ipaddress
import math

import redis

# LIMITER_LUA comes from the Lua block above.
# Load this script from an application constant into Redis at startup.
LIMITER_LUA = """
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
if not limit or limit < 1 or not window_ms or window_ms < 1 then
    return redis.error_reply("invalid limiter configuration")
end
local count = redis.call("INCR", KEYS[1])
if count == 1 then redis.call("PEXPIRE", KEYS[1], window_ms) end
local ttl_ms = redis.call("PTTL", KEYS[1])
if ttl_ms < 0 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
    ttl_ms = window_ms
end
if count <= limit then return {1, ttl_ms, count} end
return {0, ttl_ms, count}
"""


def normalized_ip(trusted_client_ip: str) -> str:
    # This function does NOT verify IP origin: the API gateway must handle that.
    ip = ipaddress.ip_address(trusted_client_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.compressed


def bucket_key(trusted_client_ip: str, hmac_key: bytes) -> str:
    normalized = normalized_ip(trusted_client_ip)
    digest = hmac.new(
        hmac_key,
        normalized.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return "rl:login:ip:v1:" + digest


def check_login_ip_limit(
    redis_client: redis.Redis,
    trusted_client_ip: str,
    hmac_key: bytes,
    limit: int = 10,
    window_ms: int = 60_000,
) -> tuple[bool, int]:
    # limit/window_ms must come only from server configuration.
    if limit < 1 or window_ms < 1:
        raise ValueError("Invalid limiter settings")

    key = bucket_key(trusted_client_ip, hmac_key)
    allowed, ttl_ms, _count = redis_client.eval(
        LIMITER_LUA, 1, key, limit, window_ms
    )
    retry_after_seconds = max(1, math.ceil(int(ttl_ms) / 1000))
    return bool(allowed), retry_after_seconds
~~~

**Usage (framework pseudocode):**

~~~python
# verified_client_ip: attribute properly populated by trusted ingress/framework.
# request.email and request.password: login data, NEVER log.
allowed, retry_seconds = check_login_ip_limit(
    redis_client,
    verified_client_ip,
    rate_limit_hmac_key_from_secret_manager,
)

if not allowed:
    return http_response(
        status=429,
        headers={"Retry-After": str(retry_seconds)},
        body={"error": "Too many requests. Please try again later."},
    )

# Proceed to account/risk limiters and semaphore before the KDF.
# Only then verify password using the Argon2id/bcrypt/... library.
~~~

**Deployment conditions:**

- **`verified_client_ip` must be securely resolved at the gateway**; `normalized_ip` only normalizes string formatting and **does not know who sent the IP**. Never pass unverified headers directly into it.
- The HMAC key must live in a **secret manager** with sufficient entropy, never hard-coded; HMAC here is used **to build limiter keys**, not to store passwords.
- Namespaces should include **environment/tenant/endpoint** per design so traffic groups do not accidentally collide.
- TTL/limit values in the example are illustrative; define tailored limits for login, signup, forgot password, reset tokens, and MFA based on risk.
- The Redis client and connections must enforce **timeouts**, TLS/proper permissions, connection caps, and dedicated metrics; define a service degradation strategy if Redis fails.
- Never treat a Redis limiter as the source of truth for **whether a password is right**. The password-hashing library and login policy remain responsible for authentication.

### Error Responses When Rate Limited

HTTP **429 Too Many Requests** with a **Retry-After** header is a standard choice for rate-limited endpoints. `Retry-After` may hold a positive number of seconds or an HTTP-date per standard; the example above uses seconds.

However, if your security policy seeks to prevent distinguishing whether an account exists, do not return fundamentally different response styles **based on user state**. Rate limits must be applied in a consistent order and manner, with messages that never reveal whether an email is registered.

## 8. Combining Per-IP with Per-Account and Global Limiters

**One IP can represent many people**, and **one attacker can control many IPs**. Resilient designs typically stack multiple layers:

| Layer | Suggested Key | Risk Mitigated | Limitations |
| --- | --- | --- | --- |
| Per-IP | Verified and normalized IP/prefix. | Single source flooding requests. | Easily bypassed by distributed IPs; may hit NAT users. |
| Per-account identifier | Normalized/hashed identifier per policy, even if user does not exist. | Many IPs targeting one account. | Can be abused to DoS a victim; avoid leaking account existence. |
| Per-IP + account | Pair of IP and identifier. | One IP repeatedly guessing one account. | Does not replace standalone account or IP limiters. |
| Device/session risk | Trusted device binding or risk traits. | Detects certain automated bot behaviors. | Device fingerprinting raises privacy issues and can be spoofed. |
| Global KDF concurrency | Number of running Argon2id/scrypt ops. | RAM/CPU exhaustion under multi-source attacks. | Cannot tell good vs. bad requests apart; needs queues and fairness policies. |
| Edge/WAF | Address, ASN, or infrastructure bot signals. | Sheds some traffic before hitting the app. | Has false positives; must not count as identity authentication. |

Do not limit **only failed logins** after running the KDF: by then the server has already paid the resource cost for every request. An **attempt quota before the KDF** protects compute capacity; failure counters and risk signals can supplement it to reduce false positives on legitimate users.

**Never build an easily abused lockout mechanism**: an adversary could intentionally send wrong passwords to lock out someone else's account. Use time-bounded, progressive limits, support channels, and additional verification instead of permanent bans after a fixed threshold.

Across multiple instances, each layer must share state or clearly allocate quotas. If per-account counters live locally on each host, adversaries multiply their effective quota by the instance count.

## 9. Defending Against Credential Stuffing and Distributed Botnets

Credential stuffing differs from pure brute force: adversaries bring **account/password pairs leaked from other services** to test. Each IP may send only one or two requests per account, while total traffic spreads across thousands of IPs.

Hence per-IP limiting alone is usually **insufficient**. Signals to watch:

- Elevated failure rates across **many identifiers**, sharing user agents or automation patterns.
- Many distinct IPs testing **a single account**.
- Unusual spikes on login/reset/MFA endpoints.
- Successful logins carrying anomalous risk patterns, such as originating from sources that mostly failed beforehand.

Additional defenses:

1. Rate-limit by **normalized account identifier**, including non-existent identifiers, carefully avoiding enumeration.
2. Monitor credential-stuffing signals and enforce **step-up authentication/MFA** when warranted.
3. Use password breach screening, encourage long passphrases, reject leaked passwords, and support phishing-resistant authentication.
4. Protect sessions and tokens, emit unusual-login alerts, and support session revocation after incidents.
5. Set distinct thresholds and actions by endpoint/risk to avoid penalizing everyone behind an organization's NAT.

**CAPTCHA is not a standalone shield**: it can be defeated by CAPTCHA-solving services or advanced automation, and adds friction for real users. Where applied, drive it via risk assessment and validate effectiveness—never use it in place of limiters, MFA, and credential protection.

## 10. Rate Limiting and Argon2id/scrypt Resource Cost

Memory-hard KDFs make every verification expensive, creating a **resource exhaustion** risk when endpoints face the Internet.

For example, if Argon2id uses `memory_cost = 65,536 KiB ≈ 64 MiB` per calculation, **20 concurrent verifications** require nearly **1.25 GiB of hashing memory**, before accounting for runtime, DB clients, caches, allocators, workers, and overhead. This is a budgeting estimate, not an exact RSS guarantee.

~~~text
Rough KDF memory budget:
    1 active op   ~64 MiB
    8 active ops  ~512 MiB
   20 active ops  ~1,280 MiB (~1.25 GiB)

This covers only KDF memory cost, not total process memory.
~~~

For **scrypt**, main ROMix memory is commonly estimated as **128 × N × r bytes**; actual memory footprint should be measured for your library and `p` parameter. For bcrypt and PBKDF2, cost lies primarily in CPU rather than large memory-hard buffers, though CPU saturation under floods remains a risk.

### Is One Limiter Enough?

**No.** Suppose 100 IPs each send 1 request simultaneously; every IP stays well below 10 requests/minute, yet the server still receives 100 concurrent Argon2id calls. You also need:

- A **global or per-instance semaphore** capping concurrent KDF executions.
- A **bounded queue** with timeouts and overload rejection policies—never queue unboundedly.
- **Per-IP and per-account rate limiting** to curb targeted traffic.
- **Monitoring of p50/p95/p99, CPU, peak RSS, queue depth, 429s, and timeouts** under realistic load.
- **Controlled load testing** before raising cost so security parameters remain intact rather than being hastily lowered to meet SLOs.

Never use rate limiting as an excuse to store passwords with plain SHA-1/SHA-256 or omit salts. Rate limiting counters online guessing and DoS; dedicated password hashing counters **offline** guessing.

## 11. When Redis Is Unavailable: Fail-Open, Fail-Closed, and Graceful Degradation

If the app relies on Redis for rate limiting, Redis can time out, disconnect, fail over, or overload. Ignoring this leads to two extremes:

- **Full fail-open:** All requests proceed; adversaries can exploit the outage to flood KDF operations.
- **Full fail-closed:** Nobody can log in, causing an outage even when the DB and password verifier are healthy.

No single policy fits every service. Choose based on your **threat model** and resources:

| Scenario | Acceptable Handling | What to Monitor |
| --- | --- | --- |
| Brief Redis slowdown | Fast timeout; optionally fall back briefly to a stricter local limiter. | Timeout rate, KDF CPU/RAM, rejected requests. |
| Privileged / sensitive recovery endpoints | Can fail closed or require an alternate verification channel. | Availability and auth incidents. |
| Standard login | Choose degraded mode matching SLO and risk; **never drop global KDF concurrency limits**. | p95/p99, login success, rejection rate. |
| Limiter state lost after failover | Quotas may partially reset if counters were not replicated. | Unusual request rates post-failover, recovery behavior. |
| Redis abused via high key cardinality | Enforce TTLs, namespace partitioning, key-count caps, and eviction monitoring. | Memory usage, evicted keys, command latency. |

**Note:** With a **per-instance** fallback limiter, quotas are no longer shared cluster-wide. It is purely a damage-control measure, not a replacement for the global policy.

Runbooks should explicitly document **what happens when limits cannot be evaluated**: reject, conditionally admit, or enter degraded mode. Never let an unhandled exception cause middleware to silently bypass all security controls.

## 12. Metrics, Testing, and Operations

### Metrics to Collect

An algorithmically correct limiter with miscalibrated thresholds still frustrates users or fails to protect the service. Measure:

| Metric Group | Examples | Purpose |
| --- | --- | --- |
| **Traffic** | Requests/second by endpoint, response codes, active bucket count. | Spot spikes and size capacity. |
| **Throttling** | 429 rate, `Retry-After` durations, throttled source count. | Check whether thresholds are too tight or too loose. |
| **Real-user impact** | Legitimate login throttle rate on corporate/CGNAT networks. | Assess false positives across shared-IP environments. |
| **KDF resources** | Argon2id p95/p99, CPU, peak RSS, in-flight tasks. | Control password-verification DoS. |
| **Limiter infra** | Redis latency, timeouts, memory/evictions, failovers. | Detect if the limiter itself becomes a bottleneck. |
| **Distributed attacks** | Multiple IPs targeting one identifier; distinct accounts probed. | Identify when per-IP limits are being evaded. |

**Privacy:** Depending on context, IP addresses can be personally identifiable data. Avoid dumping raw IPs into every log or dashboard merely for convenience; consider HMAC-hashed bucket keys, retention limits, and access controls. If using HMAC, manage key lifecycle carefully: rotating the key creates a new bucket namespace and temporarily resets active quotas, which must be accounted for in operational plans.

### Minimum Test Matrix

| Case | Expected Outcome |
| --- | --- |
| Below IP threshold | Request proceeds to account/global limiters and then password verification. |
| Above IP threshold | Consistent throttled response; RAM-heavy KDF verification is not executed. |
| Concurrent requests from same IP | Atomic counter; no quota overrun from `INCR`/`EXPIRE` races. |
| Two different IPs | Independent buckets under a per-IP policy. |
| Full vs. compressed IPv6 | Maps to the same key after normalization. |
| IPv4 vs. IPv4-mapped IPv6 | Maps to the same key after mapped-address normalization. |
| Client spoofs `X-Forwarded-For` | Does not alter `verified_client_ip` when the edge is configured properly. |
| Direct request bypassing proxy | Blocked or handled per trust boundary; spoofed headers are ignored. |
| Multiple users behind same NAT IP | Quotas and recovery policies curb false positives; no permanent lockout. |
| One user targeted from many IPs | Account limiter/risk controls still detect or restrict attempts. |
| Redis restart or failover | Degraded behavior matches policy; global KDF concurrency stays enforced. |
| Client sends oversized payload | Rejected before KDF via input/body size limits. |
| 429 response | Valid `Retry-After` if used; does not leak user existence. |
| Increasing Argon2id `m/t/p` | SLO and peak RAM re-benchmarked under new load and concurrency. |
| Valid login from rate-limited IP | Does not silently skip the limiter just because credentials appear valid. |

### An Architecture Review Scenario

Suppose a login API runs 4 instances, each capped at **8 concurrent Argon2id operations**. The team sets a per-IP rate limit of **10 requests / 60 seconds** in each instance's local memory.

Assessment:

1. For the same IP, requests spread across instances; the effective quota is **no longer guaranteed to be 10**. A shared limiter at the edge/Redis or a provably bounded distributed quota is required.
2. At one instant, `4 × 8 = 32` **KDF operations** can run simultaneously; at 64 MiB each, hashing memory alone approaches **2 GiB** cluster-wide. This is an estimate and must be checked per instance alongside overhead.
3. If an attacker uses 100 different IPs sending one attempt each, every bucket stays under the limit; per-IP alone **fails** to stop this attack. Account limiters, bot mitigation, and global KDF concurrency limits remain necessary.
4. Users in a 200-employee office sharing one IP may be disrupted by a `10/60s` quota; tune using real data and risk analysis rather than opening unbounded IP allowlists.
5. If Redis fails, the fallback mode must protect both **login availability** and KDF resources; never let exceptions skip rate limiting entirely.

## 13. Common Mistakes and Implementation Checklist

| Mistake | Why Is It Wrong? | Right Practice |
| --- | --- | --- |
| Extracting IP from client-sent `X-Forwarded-For`. | Adversaries rotate limiter keys arbitrarily. | Trust only verified proxy/ingress chains; block bypass routes. |
| Using the load balancer's IP as the key. | All users collapse into one bucket. | Extract verified client IP via trusted proxy. |
| Building buckets from unnormalized IPv6 strings. | One address has multiple representations; privacy addresses rotate. | Normalize addresses and consider prefix buckets where appropriate. |
| Counting per instance and treating it as cluster quota. | Load-balanced traffic multiplies effective quota. | Use a shared limiter or explicitly partitioned quotas. |
| Uncoordinated separate `INCR` and `EXPIRE`. | Crash between commands leaves keys without TTL. | Use atomic script/transaction/primitive. |
| Permanently banning IPs after a few failures. | Causes DoS for NAT users and false positives. | Time-bounded limits, adaptive controls, and recovery workflows. |
| Relying solely on IP limits against credential stuffing. | Botnets use many IPs with few requests each. | Combine with per-account/identifier limits and risk signals. |
| Counting wrong passwords only after running KDF. | Fails to protect CPU/RAM against floods. | Apply attempt quotas before KDF; supplement with failure counters as needed. |
| No KDF concurrency limit. | Many IPs staying under per-IP quota can still exhaust RAM. | Enforce semaphore / bounded queue alongside limiters. |
| Raising thresholds until 429s disappear. | Can strip away attack prevention. | Balance false positives, latency, and security objectives. |
| Lowering Argon2id cost because a per-IP limiter exists. | Leaves hashes unprotected if the DB leaks. | Maintain strong KDF and adequate resources; benchmark on target infra. |
| Leaving Redis-down behavior undefined. | Can accidentally fail-open or cause an outage. | Define graceful degradation / fail-closed rules and monitor errors. |
| Logging IPs, passwords, or raw tokens indiscriminately. | Creates privacy risks and credential exposure. | Log safely with pseudonymized keys, retention, and ACLs. |

### End-of-Lesson Checklist

1. **Client IP** is resolved through a trusted reverse-proxy chain, never taken directly from self-asserted forwarded headers.
2. IPv4/IPv6 addresses are **parsed and normalized**; clear policy exists for exact IP vs. prefix grouping.
3. Rate-limiting algorithm and **limit/window/burst** parameters are chosen per endpoint and benchmarked against real traffic.
4. Counters are shared **atomically** across instances or use an explicitly designed quota distribution.
5. Rate limiting runs **before** Argon2id/scrypt/bcrypt/PBKDF2 verification; oversized inputs are rejected at the edge.
6. **Account-based limiters and risk signals** defend against multi-IP attacks while avoiding victim-harming lockouts.
7. A **global KDF concurrency limit** and bounded queue are enforced with CPU/RAM/p95/p99 monitoring.
8. Throttled responses are consistent (e.g., HTTP 429/`Retry-After`) without leaking account existence.
9. Passwords are still stored via **dedicated password hashing with unique salts and cost**, never replaced with raw SHA-256.
10. Failure policies for Redis/proxy outages are defined; tested for spoofing, NAT, IPv6, races, distributed traffic, and failover.
11. Passwords, peppers, tokens, and unnecessary PII are excluded from Redis keys, logs, and metrics, with strict retention and access controls.
12. Thresholds are monitored over time and tuned with evidence; **never equate low 429 counts with a secure system**.

**Remember:** Per-IP rate limiting is an **online defense layer** against abusive authentication traffic and DoS against the password hasher. It is trustworthy only when **IP addresses come from a trusted proxy**, counters stay consistent across instances, and thresholds do not harm shared-IP users. Full protection requires combining it with account-based throttling, concurrent KDF limits, MFA/risk assessment, and properly configured Argon2id/scrypt/bcrypt/PBKDF2. **Rate limiting does not stop offline password guessing against a stolen database copy.**

**References:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [RFC 6585 — HTTP 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585), [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Always verify CDN/proxy, framework, and Redis documentation for the exact versions deployed in production.
