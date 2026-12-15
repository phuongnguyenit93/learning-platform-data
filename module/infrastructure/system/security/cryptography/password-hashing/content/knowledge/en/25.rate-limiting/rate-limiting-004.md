# Distributed Rate Limiting

**Distributed rate limiting** is a mechanism that caps the frequency or amount of resources an actor can consume **across an entire service running over multiple instances, containers, hosts, or deployment regions**. Rather than letting each host count login attempts independently, the system must **share or partition quotas** so an attacker cannot spread requests across hosts to receive a total budget multiplied by the host count.

This lesson belongs to the **Rate limiting** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords securely against **offline guessing**, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, choosing KDF costs, upgrading hashes, and protecting the login flow. Within this, distributed rate limiting provides the **online** defense layer: curbing brute force, credential stuffing, account-recovery spam, and resource abuse when many requests force the server to run CPU/RAM-intensive password KDFs.

> **Key takeaway:** Rate limiting does not replace password KDFs, salts, strong passwords, or MFA/passkeys. KDFs raise the cost of testing one candidate **against a stolen hash**; rate limiting bounds requests or resources **through a live endpoint**. Multi-node systems must explicitly define **global quotas, actor-identification keys, consistency guarantees, atomic counter updates, and outage policies when the counter store fails**.

## 1. Why Is Per-Host Limiting Insufficient?

Suppose a login API runs four instances behind a load balancer. Each instance uses an in-RAM variable allowing at most **10 requests/minute per IP**:

```text
                        Load balancer
                             |
              +--------------+--------------+
              |              |              |
           Node A          Node B         Node C         Node D
         10 req/min      10 req/min     10 req/min     10 req/min
              |              |              |              |
              +--------------+--------------+--------------+
                         Same login endpoint
```

If requests are distributed fairly evenly, an actor can achieve a total effective quota of **roughly 40 requests/minute** instead of 10. When autoscaling from four to eight nodes, the effective quota can grow further. If a pod restarts, its in-RAM counters reset; if a client switches regions, counters in the new region have no knowledge of requests already admitted in the old region.

These situations are not necessarily "Redis bugs" or "load balancer errors." The system simply defined a **per-node** limit when the security requirement was **service-wide**.

| Mechanism | Where Counting Happens | What Can Happen |
| --- | --- | --- |
| In-process RAM counter per instance | Each process | Total requests scale with processes/replicas; restarts wipe counts |
| Sticky sessions | Client pinned to one node | Unreliable when bots drop cookies/change IPs, nodes fail, or autoscaling runs |
| Shared DB/Redis counters | Shared state store | Nodes can enforce a single budget if updates are **atomic** |
| Shared API gateway limits | Ingress layer | Sheds load early, though bypass paths, multi-gateway, and multi-region still matter |
| Pre-allocated regional budgets | Multiple regional counters | Lowers latency, but budgets can drift and require allocation/rebalancing rules |

A **global limit** is a business/security requirement—it does not magically appear merely from putting a load balancer or Redis in place. You must define where a request is counted, which nodes share a budget, and when error margins are acceptable.

## 2. Which Threats Does Rate Limiting Mitigate?

In an authentication service, several attacks generate high request volume with distinct patterns:

| Attack Pattern | Characteristics | Related Controls |
| --- | --- | --- |
| **Online brute force** | Trying many passwords against one account | Per-account and source limits, backoff, MFA |
| **Password spraying** | One or a few common passwords across very many accounts | Source/source-group limits, behavioral signals, distributed detection |
| **Credential stuffing** | Testing username/password pairs leaked elsewhere | Attempt limits, MFA/passkeys, risk assessment, unique passwords |
| **Password-reset spam** | Repeatedly requesting recovery emails/SMS | Channel/identifier send limits, cooldowns, anti-harassment |
| **Reset-token/OTP guessing** | Trying many values within a validity window | Short TTLs, high-entropy tokens, single-use, attempt caps, rate limits |
| **KDF exhaustion** | Forcing the server to run many expensive Argon2id/scrypt/bcrypt/PBKDF2 ops | Rate limits **before** KDF, admission control, concurrent verification cap |
| **Account enumeration** | Probing account existence via differing responses | Generic errors, consistent limits, timing/status/header evaluation |

**Critical distinction:** Once a password hash database is stolen, attackers can test candidates **offline** without ever calling the login API. Rate limiting cannot govern attempts occurring outside your infrastructure. Defense there relies on a dedicated password KDF, unique random salts, and hard-to-guess passwords.

Conversely, raising KDF cost cannot replace rate limiting: every valid verification consumes resources on **your own servers**. When bots send enough requests, costlier KDFs make CPU/RAM overload protection even more critical.

## 3. Which Keys Should You Limit By?

No single key stops every abuse pattern. Designs commonly combine **multi-dimensional rate limiting**:

| Limiting Dimension | When Useful | Skew / Risks to Consider |
| --- | --- | --- |
| **Source IP address** | Curbing bursts from a clear origin | Shared NAT, CGNAT, VPNs, corporate networks; distributed botnets |
| **IP prefix or network/ASN** | Catching rotating groups of nearby IPs | Can affect innocent users on the same ISP |
| **Normalized account identifier** | Limiting attempts targeting one victim from many IPs | Can be abused to lock out / DoS a victim |
| **IP + identifier pair** | Limiting a single source attacking one specific account | Distributed botnets or multi-account spraying can still slip through |
| **Session/device signal** | Measuring behavioral continuity on the client | Cookies/device IDs can be cleared or spoofed |
| **API route / action** | Separating login, reset, MFA, signup by cost and risk | Alternate routes performing the same action may be overlooked |
| **Tenant / organization** | Protecting an organization's quota and multi-tenant isolation | One noisy source can disrupt valid users in the same tenant |
| **Global service budget** | Stopping traffic or KDF surges from exhausting infrastructure | Avoid mass rejections without sensible prioritization |

A single request may need to satisfy multiple conditions simultaneously:

```text
allow_request =
    under_source_limit
    AND under_identifier_limit
    AND under_source_identifier_limit
    AND under_endpoint_budget
    AND available_KDF_capacity
```

Limits do not all have to share the same unit. You can cap **request calls**, **email dispatches**, **MFA tries**, **in-flight KDFs**, or **estimated work units** per action. Each dimension targets a specific abuse vector and carries its own false-positive trade-offs.

### Avoid Differing Account Keys for Existing vs. Non-Existent Accounts

If the limiter tracks only `user_id` after finding an account, while non-existent identifiers lack a corresponding counter, requests may receive different `429` responses, latencies, or headers **depending on whether the account exists**.

When keying by identifier before authentication, normalize according to product identity rules and derive the bucket key using **HMAC with a server-side secret**:

```python
import hashlib
import hmac


def identifier_bucket_key(normalized_identifier: str,
                          secret_key: bytes) -> str:
    digest = hmac.new(
        secret_key,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return "rl:login:identifier:" + digest
```

This is an example of a **bucket key**, not a way to store user passwords. Manage the secret like a system credential; keep normalization rules consistent across nodes, and never promote an unverified email into a trusted account ID. Even when HMAC-hashed, buckets correlate activity over time; enforce TTLs, restrict access, and never assume the data is fully anonymous.

## 4. Common Distributed Rate-Limiting Algorithms

Different algorithms carry different **semantics**, especially for bursts:

| Algorithm | Model | Pros | Weaknesses / Trade-offs |
| --- | --- | --- | --- |
| **Fixed window counter** | Counts within fixed calendar windows | Cheap, easy to implement via atomic increment | Allows bursts up to nearly **2x** the limit across window boundaries |
| **Sliding log** | Stores request timestamps within a lookback window | Nearly exact count over any trailing interval | High memory and CPU per request; requires log pruning |
| **Sliding window counter** | Estimates using current and previous window counters | Less storage than sliding log | Approximates actual request distribution |
| **Token bucket** | Bucket of capacity `B`, refilling at `r` tokens/sec | Permits bounded bursts with clear long-term rate | Requires state/timestamps and atomic updates |
| **Leaky bucket / queue** | Requests drain at a controlled pace | Smooths processing rate | Queues add latency; require bounds and timeouts |
| **GCRA** | Controls next allowed arrival time on a theoretical schedule | Very compact state representation | Requires exact understanding of burst tolerance and time math |

**Fixed-window example:** Configured for at most 10 requests/minute, a client can send 10 requests in the last second of one minute and 10 in the first second of the next. Within roughly 2 seconds across the boundary, 20 requests are legitimately admitted. That is not a race bug; it is **fixed-window semantics**.

**Token-bucket example:** A bucket with `B=10` and refill `r=1` token/second allows a burst of up to 10 requests when full (at 1 token each), then requires waiting at the refill rate. Intuitive formula:

\[
\mathrm{tokens}_{new}
=\min(B,\mathrm{tokens}_{old}+r\Delta t).
\]

If `tokens_new >= cost`, the request is admitted and `cost` is deducted; otherwise return a rejection or retry-after. **The formula itself does not guarantee correctness across multiple nodes**: nodes must update state **atomically**, or two nodes can both see enough tokens and both admit requests.

### Which Algorithm to Choose?

For login, token bucket or sliding window usually fits well when you want to **cap both bursts and sustained rates**. Fixed window can work for lower-risk quotas provided boundary behavior is understood. To protect RAM-heavy KDFs, **concurrent executions** matter just as much as requests/minute: token buckets and semaphores/admission controls govern **two distinct quantities**.

Never blindly copy thresholds from another service. Policies should match real traffic distributions, credential-stuffing risk, shared-network patterns, and server capacity.

## 5. Multi-Node Rate-Limiting Architecture

A reference architecture:

```mermaid
flowchart TB
    C["Clients / bots"] --> E["Edge, WAF, API gateway"]
    E --> L["Load balancer"]
    L --> A["Auth node A"]
    L --> B["Auth node B"]
    L --> D["Auth node C"]
    A --> R[("Distributed rate-limit store")]
    B --> R
    D --> R
    A --> K["Bounded KDF worker pool"]
    B --> K
    D --> K
    K --> P[("Password record store")]
    R --> M["Rate-limit metrics / alerts"]
    K --> M
```

**Layer responsibilities:**

1. **Edge/gateway:** Absorbs massive bursts before requests penetrate deep into the service; validates body/payload length, WAF rules, and per-IP limits. Every public entry point must enforce equivalent policies; an unguarded internal or mobile API endpoint bypassing the gateway creates a bypass vector.
2. **Auth nodes:** Apply limits by identifier/account/application context before executing expensive KDF operations.
3. **Distributed store:** Holds shared counters or token buckets, requiring atomic operations, TTLs, and fault tolerance. Redis is common, though it does not inherently guarantee strict cross-region consistency.
4. **KDF worker pool:** Caps simultaneously executing Argon2id/scrypt/bcrypt/PBKDF2 tasks with a bounded queue and timeouts, independent of request quotas.
5. **Metrics/audit:** Tracks admit/deny rates, impacted actors, store latency, Redis errors, and CPU/RAM.

A system can layer **multiple limiters**: cheap edge controls to shield infrastructure, app-level limiters aware of auth semantics, and admission controls near the KDF to guard CPU/RAM. This is defense in depth, not three interchangeable counters.

## 6. Race Conditions: Why Counting Must Be Atomic

Suppose a bucket has exactly one token left. Two nodes process requests concurrently:

```text
Time            Node A                       Node B
-----------------------------------------------------------
t0             read tokens = 1              read tokens = 1
t1             check: enough                check: enough
t2             write tokens = 0             write tokens = 0
t3             admit request A              admit request B

Result: 2 requests admitted despite only 1 token remaining.
```

Common anti-pattern:

```python
# WRONG PSEUDOCODE: non-atomic multi-step read/modify/write.
tokens = store.get(bucket_key)
if tokens >= 1:
    store.set(bucket_key, tokens - 1)
    allow_request()
```

Issuing Redis `GET` then `SET` does not fix the race, no matter how fast both run. Correct implementations must ensure **condition evaluation and state mutation occur as a single atomic operation**:

- Use atomic increments with proper TTL handling for fixed windows.
- Use a **Lua script** or verified atomic transaction / compare-and-set primitive for token bucket / GCRA.
- Use conditional atomic updates in a relational DB if request rate and latency allow.
- In Redis Cluster, if a script touches multiple keys, handle **hash slots** and cross-slot restrictions; never assume atomic transactions across independent shards.

Atomicity on **one primary of one shard** does not imply an active-active multi-region setup shares that same consistency guarantee. Under failover or replication, architecture must explicitly define durability and potential quota overrun tolerances.

## 7. Redis Lua Example: Atomic Single-Key Token Bucket

The following example demonstrates **read → refill → decide → write** inside a single Redis Lua script so concurrent requests hitting the same key execute atomically on that primary. It does **not** implement atomic multi-dimensional rate limiting, global multi-region quotas, or concurrent KDF caps on its own.

```lua
-- Illustrative script for a server-computed Redis key.
-- KEYS[1]: bucket key on a single Redis primary.
-- ARGV[1]: capacity > 0
-- ARGV[2]: refill_per_ms > 0 (tokens per millisecond)
-- ARGV[3]: cost > 0 and <= capacity
-- ARGV[4]: ttl_ms >= ceil(capacity / refill_per_ms)
-- Parameters and keys must be validated at the application layer.

local capacity = tonumber(ARGV[1])
local refill_per_ms = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttl_ms = tonumber(ARGV[4])

local clock = redis.call("TIME")
local now_ms = tonumber(clock[1]) * 1000
             + math.floor(tonumber(clock[2]) / 1000)
local old = redis.call("HMGET", KEYS[1], "tokens", "last_ms")
local tokens = capacity
local last_ms = now_ms

if old[1] and old[2] then
    tokens = tonumber(old[1])
    last_ms = tonumber(old[2])
end

-- Prevent backward clock jumps from producing negative elapsed refill time.
if now_ms < last_ms then now_ms = last_ms end
local elapsed_ms = now_ms - last_ms
tokens = math.min(capacity, tokens + elapsed_ms * refill_per_ms)

local allowed = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
end

redis.call("HSET", KEYS[1],
           "tokens", string.format("%.12f", tokens),
           "last_ms", now_ms)
redis.call("PEXPIRE", KEYS[1], ttl_ms)

local retry_ms = 0
if allowed == 0 then
    retry_ms = math.ceil((cost - tokens) / refill_per_ms)
end
return {allowed, retry_ms}
```

**Conditions and limitations of this example:**

1. `capacity`, `refill_per_ms`, `cost`, and `ttl_ms` must be **validated** with explicit bounds. Never let clients specify `cost=0`, negative numbers, `NaN`, infinity, or an unbounded memory-retaining TTL.
2. The script uses **Redis server time**, reducing clock skew across auth nodes; however, the Redis host clock can still drift. For strict guarantees, test timing and replication behavior on your exact Redis version.
3. Token calculations use **floating point**, introducing rounding error. Financial or strict-quota workloads may require fixed-point integers and overflow protection.
4. `ttl_ms` must be long enough not to evict a bucket **before it can refill back to full**. Under steady traffic, the script refreshes TTL, keeping many buckets alive; enforce key-count quotas and monitor memory.
5. Even when rejected, the example updates the timestamp and refilled tokens; this does not "penalize extra" for missing tokens, while keeping state current.
6. In Redis Cluster, `KEYS[1]` must route to the right shard. The script is atomic **for the key processed there**; it does not automatically cover cross-layer limits or uncommitted writes lost during failover.
7. This is **educational code for understanding state and atomicity**, omitting deployment hardening, sandboxing, version pinning, retries, telemetry, real tests, and full Redis topology handling. In production, prefer maintained rate-limiting libraries or thoroughly audited/load-tested implementations.

If used for **login**, `allowed=1` means only that the request **may proceed to the next authentication step**, not that the password is valid or a session was granted.

## 8. Multiple Concurrent Limits: Cross-Key Atomicity

Suppose login must satisfy both an **IP bucket** and an **identifier bucket**:

```text
bucket A = rl:login:ip:<key>
bucket B = rl:login:identifier:<key>

Request allowed when both A and B have remaining budget.
```

If the application **deducts bucket A first, then bucket B**:

1. Bucket A has tokens: deduction succeeds.
2. Bucket B is empty: returns `429`.
3. The request is blocked, yet bucket A's budget was already spent.

This "partial debit" can make legitimate clients hit limits sooner—especially if bots deliberately spam exhausted usernames. Depending on policy, **charging every attempt to the source bucket** may be intentional; however, if the requirement is **deduct only when all checks pass**, that becomes a true transaction problem.

### Handling Strategies

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| **Apply limiters sequentially, treating blocked attempts as source attempts** | Easy to implement; abusive requests still penalize the source bucket | Not all-or-nothing; must document order and semantics |
| **Check-and-debit multiple keys in one Redis script** | Decides and updates multiple buckets together on one shard | Requires shared hash slot; cannot span multiple Redis Cluster shards arbitrarily |
| **Global/coarse quota at edge + separate app limiters** | Separates concerns, reduces cross-layer transaction needs | Does not guarantee simultaneous multi-dimension admission under one lock |
| **Centralized transactional quota service** | Supports strict policies and clear state | Adds latency, SPOF/availability concerns, and operational cost |
| **Regional budgets with reconciliation** | Good for low cross-region latency | Global total may temporarily overrun or under-utilize during traffic shifts |

The word "distributed" does not obligate updating every bucket in a single global transaction. What is mandatory is **explicitly defining your consistency guarantees**, measuring their impact, and never claiming a "strict global 5 attempts" guarantee if your counters are eventually consistent.

## 9. Resolving Client IPs Behind Proxy Infrastructure

IP limiting can be bypassed or cause collateral lockouts if source addresses are resolved incorrectly.

### Never Trust Client-Sent `X-Forwarded-For`

A request may contain:

```http
X-Forwarded-For: 203.0.113.10
```

This header is **not inherently trustworthy**. If the application picks the first address without a strictly configured trusted proxy chain, clients can forge the header to **rotate IP buckets** arbitrarily.

The application must know its **trusted proxies/hops**, how ingress appends or overwrites IPs, and the exact extraction logic. Preferably have the **gateway normalize source metadata** and pass it over an authenticated internal channel rather than trusting raw Internet headers.

### IPv4, IPv6, NAT, and Shared Networks

- **CGNAT and corporate Wi-Fi:** Many real users share one IP; tight IP limits cause mass false blocks.
- **IPv6 privacy addresses:** Clients can rotate addresses within the same prefix; `/128`-only limits are easy to evade. Grouping by prefixes like `/64` requires policy evaluation rather than assuming one prefix fits all ISPs.
- **VPNs, proxies, botnets:** One actor can use many IPs; combine with identifiers, behavior, sessions/tenants, and other signals.
- **Mobile networks:** Clients switch IPs between requests; IP-only limits fail to protect targeted accounts.

Never treat an IP address as definitive proof of user identity. For network and device metadata, enforce retention caps, access controls, and data-protection policies.

## 10. Multi-Region and Multi-Datacenter: Consistency vs. Latency?

A service running in two regions may place **two Redis stores near each region's auth nodes**:

```text
                  Global traffic routing
                    /             \
               Region A         Region B
              Auth nodes        Auth nodes
                 |                 |
              Redis A           Redis B
                    \             /
                  Sync / replication
```

If Redis A and Redis B sync via **asynchronous replication**, an actor can nearly exhaust a quota in Region A and switch to Region B before state replicates. If each region enforces the full global quota locally, total attempts can **multiply by the number of regions**.

### Three Approaches

1. **Single global quota decision point:** Requests from all regions call a central service/primary. Simplifies consistency, at the cost of cross-region latency, network overhead, and central-region dependency.
2. **Partitioned regional budgets:** Split total quota `Q` into `Q_A + Q_B <= Q` per period when a hard total cap is required. However, quiet regions leave idle quota while busy regions throttle early; rebalancing requires anti-double-spend coordination.
3. **Eventually consistent counting/replication:** Lowers latency and preserves regional independence, but permits overruns during the replication lag window. Treat the overrun margin as an explicit risk decision, not a strict quota.

### Architectural Questions to Answer

- **Must the global limit be exact**, or is a brief overrun over seconds/minutes acceptable?
- During a cross-region network partition, should the service **continue with local limits** or halt high-risk actions?
- How many requests/KDFs can each region absorb while isolated?
- Can centralized check costs be lowered by applying cheap edge limiters first?
- Do **high-risk actions** like password reset, OTP guessing, or MFA changes require stricter guarantees than standard login?

No single choice always wins. **Consistency, latency, and availability** impose trade-offs under partitions. Document supported guarantees and test real failover/multi-region scenarios.

## 11. When Redis or the Quota Service Fails: Fail-Open or Fail-Closed?

A difficult failure mode of a distributed limiter is becoming a **critical dependency of login**. If the counter store is unavailable, options include:

| Policy | Consequence | When to Consider |
| --- | --- | --- |
| **Fail-open:** keep processing requests on limiter error | Legitimate users continue logging in, but attackers get high attempt rates | Only when risk is acceptable, other guards remain, and monitoring is tight |
| **Fail-closed:** reject when quota cannot be verified | Prevents unthrottled guessing, but limiter outages take login offline | Sensitive actions or strict assurance requirements with support alternatives |
| **Conservative local fallback** | Each node enforces a small in-RAM budget during store failure | Curbs abuse partially, though **lacks accurate global quotas** |
| **Action-tiered degraded mode** | Normal login continues with tight caps; resets/admin MFA pause or require step-up | Tiered risk policy designed ahead of incidents |

**Never flip a single fail-open/fail-closed switch across all endpoints without impact analysis.** Locking every user out of login over a Redis hiccup causes a broad outage, yet permitting **unlimited** OTP/reset attempts when Redis fails can open a critical vulnerability.

### Fallback Modes Need Hard Bounds

When using local fallbacks, each node must enforce **strict caps on RAM/buckets**, cleanup, request rates, and KDF concurrency. Across `N` nodes, total fallback budget scales by `N`; never claim the global policy remains intact while the shared store is down.

**Circuit breakers** cut calls to a failing store to prevent cascading failures, but a circuit breaker **is not a rate limiter**. Emit telemetry and alerts tracking when degraded mode enters/exits and how many requests are allowed or denied under it.

### Redis Failover and Lost Recent Writes

An atomic Redis Lua script ensures consistency **during execution on one primary**, yet under asynchronous replication, recent counter writes may not have reached a replica before failover. After promoting a new primary, counters can **revert to older values**, restoring spent budget. This is distinct from `GET`/`SET` races.

Synchronous write acknowledgments, durable storage, or stronger replication reduce this risk at higher latency/cost. For strict security guarantees, use a quota store with a **stronger consistency model** rather than claiming Redis async replication prevents overruns across all failures.

## 12. Protecting the Password KDF Itself from Overload

**Distinguish two defense layers:** when creating a new password hash, generate a unique salt via a **CSPRNG** (cryptographically secure pseudorandom number generator); on verification, use the stored salt and cost. Salts and KDFs harden leaked hashes **offline**, whereas rate limiting and admission control shield **online** endpoints. Never substitute IP, identifier, or rate-limit bucket info for a salt.

Requests-per-minute limits are insufficient when each verification uses tens of MiB of RAM and heavy CPU. Suppose an instance configures Argon2id with **64 MiB** working memory per hash. Allowing 100 concurrent verifications theoretically demands nearly **6.25 GiB**:

\[
100 \times 64\ \mathrm{MiB}=6400\ \mathrm{MiB}\approx6.25\ \mathrm{GiB}.
\]

This figure **excludes** application memory, runtime, workers, OS, and algorithm/library overhead. What you must bound is **actual simultaneous KDF executions**, not just requests/minute.

### Pre-KDF Admission Control Layer

```text
HTTP request
    |
    v
Validate shape/body size + trusted client metadata
    |
    v
Distributed rate-limit decision
    |
    v
Acquire bounded KDF slot / semaphore
    |
    +-- no slots / queue full -> controlled rejection
    |
    v
Load password record, verify with stored KDF and metadata
    |
    v
Release slot in finally; run MFA/risk/session per policy
```

In practice, record lookup and per-identifier rate limiting may interleave; design so **account existence is not leaked** via status, body, or timing. Regardless of exact ordering, protect the endpoint **before running heavy KDFs** and cap simultaneous verifications.

### Not Every Request Has Equal KDF Cost

- **Argon2id:** Tuned by `memory_cost`, `time_cost`, and `parallelism`; RAM scales with config and concurrency must be measured.
- **scrypt:** Memory/compute driven by `N, r, p`; validate bounds to avoid excessive allocations.
- **bcrypt:** `cost` scales CPU roughly exponentially (`2^cost`); many implementations truncate inputs at **72 bytes**.
- **PBKDF2:** `iterations` scales PRF/HMAC work; primarily compute-bound.

With legacy records carrying varying costs, **raw request rate limits do not predict total CPU/RAM work**. You can consider server-computed "cost unit" budgets paired with hard CPU/RAM caps, while never letting clients supply cost parameters or forcing endpoints to run unvalidated expensive KDFs.

**Never weaken KDF costs below safe offline-resistance levels just because login gets spammed.** Address access limits, capacity sizing, and data protection from both sides.

## 13. Rate Limiting and Account Enumeration: Consistency Matters

Per-identifier limits can leak accounts if handling differs:

```text
Non-existent identifier: no bucket created -> always generic login error
Existing identifier:     after a few tries -> 429 + Retry-After
```

An attacker can repeat requests and deduce which identifiers exist **even with wrong passwords**.

### How to Reduce Leakage

1. Derive identifier keys from the **normalized input string** using the same rules regardless of whether lookup finds a user.
2. Ensure masked credential failures share a **compatible public response surface**: status, code, headers, redirects, and messages must not casually expose account state.
3. Apply **client/source** and behavioral limits so real accounts alone are not the only trigger for throttling.
4. Evaluate timing differences when non-existent accounts skip the KDF; dummy verifiers can help in appropriate contexts, provided concurrency is capped against DoS.
5. Monitor **account lockout abuse**: attackers may deliberately fill a victim's bucket. Favor backoff/step-up/support mechanisms over prolonged global lockouts.
6. Never return messages like **"Account X has 2 attempts remaining"** before full authentication, as that leaks account state.

A rate limiter may return `429 Too Many Requests` when requests **hit a public policy limit**. What matters is that **the condition triggering 429 does not depend on a secret you are protecting**. If using distinct 429 policies across endpoints, design and test them as an explicit **API contract**.

## 14. HTTP Responses, `Retry-After`, and User Experience

When a request is limited, HTTP `429 Too Many Requests` fits many APIs. You may include `Retry-After` with an estimated wait time, for example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 30

{
  "code": "TRY_AGAIN_LATER",
  "message": "Too many requests. Please try again later."
}
```

**Limitations of this example:**

- `Retry-After: 30` is **illustrative only**, not a guarantee the server will accept a request in exactly 30 seconds. Window or token-bucket limiters return an estimate; ongoing traffic from the same actor can change state.
- Do not reveal remaining attempts for a **specific account** to unauthenticated callers.
- For wrong passwords still within quota, return the protocol's generic auth failure; when throttled, responses must not become an account-existence oracle.
- Clients should not blindly hammer password login retries on 429. Respect backoff, help users verify credentials, and offer safe recovery channels.
- Where both gateway/CDN and auth services enforce limits, prevent conflicting headers or confusing retry signals.

Legitimate users on shared networks can be throttled by others' traffic. UIs should provide clear next steps rather than encouraging rapid re-clicks; support low-password-friction methods like **passkeys/WebAuthn**, design controlled exceptions, and track false positives.

## 15. Sample Rate-Limiting Policies Across Auth Flows

The following table is **illustrative only**. **Do not copy these into production verbatim**: size them to actual traffic, system sensitivity, KDF load, and NAT populations.

| Entry Point | Illustrative Limit / Component | Goal | Warning |
| --- | --- | --- | --- |
| `POST /login` | Source token bucket, identifier bucket, and source-identifier pair | Stop brute force and stuffing | Avoid locking out victims by identifier; prevent enumeration |
| `POST /forgot-password` | Identifier cooldown + source/channel email/SMS budget | Curb spam and delivery costs | Keep response neutral whether account exists or not |
| `POST /reset-password` | Source and token-flow submit limits, TTL, single-use token | Stop spam/replay and protect DB/KDF | Never put raw tokens in keys/logs; consume atomically |
| `POST /mfa/verify` | Per-challenge and source attempt limits, short timeout | Stop OTP guessing | Never rely solely on IP; block token reuse |
| `POST /register` | Source, behavioral, and delivery quotas | Stop automated signups and mail spam | Avoid leaking existing emails via responses |
| `POST /credential/change` | Re-authentication/step-up + tight per-session and account limits | Protect sensitive changes | One valid session must not allow unlimited mutations |

**Quantitative design exercise:** A per-source token bucket with `B=20` and refill `r=1/3` token/second (averaging 20/min) still admits an instant burst of 20 requests when full. If the KDF worker pool has only 8 slots, the system still needs **bounded queuing or rejection** for the overflow, because rate budget and concurrency are distinct dimensions.

Against **password spraying**, per-account buckets alone fail: each account sees only one guess while bots probe thousands of accounts. Combine source, route, tenant, and distributed behavioral signals. Conversely, IP buckets alone fail against **botnets** and penalize shared networks.

## 16. Operations, Observability, and Alerting

A distributed rate limiter requires **observability** to verify whether it is protecting the service or harming legitimate users.

### Recommended Metrics

| Metric | Meaning |
| --- | --- |
| `rate_limit_decision_total{route,dimension,outcome}` | Admitted/blocked requests split by limiting dimension |
| `rate_limit_store_latency_ms` | p50/p95/p99 for limiter decisions, by region/node |
| `rate_limit_store_errors_total` | Redis/store errors, timeouts, retries, failovers |
| `rate_limit_degraded_mode_active` | Whether local fallback / fail-open / fail-closed is active |
| `rate_limit_active_bucket_count` | Active buckets stored and cardinality-driven memory growth |
| `kdf_inflight` and `kdf_queue_depth` | Running and queued KDF operations |
| `kdf_verify_latency_ms` and `kdf_resource_errors_total` | Real load of Argon2id/bcrypt/scrypt/PBKDF2 |
| `auth_success_failure_ratio` | Shifts in valid vs. failed logins across relevant cohorts |
| `rate_limit_false_positive_signals` | Support complaints or block rates for legitimate cohorts |

**Never put raw usernames, emails, tokens, or IPs in metric labels.** That causes time-series explosion (*high cardinality*) and exposes PII in dashboards. Stick to route, policy type, zone, outcome, and low-cardinality labels; use access-controlled request/correlation IDs and secret-scrubbed logs for investigations.

### Useful Alerts

- Sharp jump in `deny` rate by route or region, especially alongside credential-stuffing indicators.
- Rising Redis/store latency or errors, or multiple nodes entering degraded mode simultaneously.
- Growing KDF queues, RAM exceeding budget, or surging p95/p99 login latency.
- Abnormal bucket/counter cardinality surge from an actor generating random identifiers.
- Spikes in account lockouts/cooldowns or support tickets after policy changes.
- Regional drift or failovers altering effective limits.

**Do not treat high denial volume alone as definitive proof of an attack.** Legitimate login waves from app launches, retry storms during network incidents, or a campus sharing one NAT IP can produce similar patterns. Correlate multiple signals and account for false positives.

## 17. Protecting the Rate-Limit Store Against Abuse and Data Leaks

The counter store can be abused even if it holds no password hashes:

1. **Key-space explosion:** Attackers send millions of random identifiers, creating millions of buckets. Enforce TTLs, input length/format checks, source limits before bucket creation, memory budgets, and cardinality monitoring.
2. **Memory pressure:** Each bucket holds timestamps/counters; scripts refreshing TTLs keep entries alive. Configure evaluated eviction policies, quotas, and safe cleanup.
3. **Key injection / collision:** Use prefixed/namespaced keys, consistent normalization, unambiguous delimiters, and HMAC for sensitive identifiers. Never embed unvalidated raw inputs that could collide with other namespaces.
4. **Unauthorized resets:** A mis-scoped service could delete buckets or reset counts to bypass limits. Enforce Redis ACLs, per-service permissions, TLS, and config-change audits.
5. **Sharing Redis with critical state:** Heavy rate-limiter traffic can starve caches, sessions, or queues sharing the same unisolated cluster.
6. **Logging sensitive data:** Never write candidate passwords, raw reset tokens, OTPs, or session tokens into keys, logs, traces, or telemetry; minimize PII.
7. **Clock skew or time manipulation:** Multiple nodes computing windows on local clocks can drift. If relying on Redis server time, verify failover impacts and store clock stability.

### Illustrative Key Design

```text
rl:v1:login:ip:<source-key>
rl:v1:login:identifier:<hmac-normalized-id>
rl:v1:login:source-identifier:<hmac-composite>
rl:v1:forgot:identifier:<hmac-normalized-id>
rl:v1:mfa:challenge:<server-side-challenge-ref>
```

Values in `<...>` are placeholders. In Redis Cluster, using hash tags like `{tenant}` to co-locate keys in one slot requires care: grouping too many keys creates **hot shards**, while client-controlled hash tags risk uneven distribution. Never embed secret tokens in keys even with TTLs.

## 18. Distributed Testing: Verify Races and Failover

Testing a limiter sequentially from a single client on one host does not prove it works when a load balancer spreads traffic across instances.

| Test Case | Expectation |
| --- | --- |
| 100 concurrent requests across multiple nodes for a small bucket | Admissions match quota and burst policy without read-modify-write race overruns |
| Autoscale from 2 to 8 replicas | **Service-wide** quota does not accidentally scale with replica count |
| Restarting one instance | Does not wipe shared buckets in the store |
| Requests at fixed-window boundaries | Boundary burst behavior is understood and handled/accepted |
| IPs via trusted proxy | Spoofed client headers cannot change source buckets |
| Multiple users behind one NAT IP | False positives evaluated; policy does not lock out all valid users |
| One user targeted by multi-IP botnet | Identifier limiter still curbs brute force |
| Spraying across many identifiers | Source/tenant/behavioral limiters detect it, not just per-account |
| Millions of non-existent identifiers | No memory explosion; quotas do not cause account enumeration |
| Redis timeout/disconnection | Configured fail-open/closed/fallback behavior triggers with alerts |
| Redis failover during counter writes | Quantifies risk of lost recent writes and temporary overruns |
| Switching traffic between two regions | Matches global quota guarantee or documented overrun margin |
| KDF worker pool full | Bounded reject/queue; no OOM or unbounded queues |
| Reset/MFA/OTP endpoints spammed | Separate quotas; no inappropriate shared buckets |
| Existing vs. non-existent accounts | HTTP status/headers/body/timing do not leak accounts outside policy |
| Retried requests after timeout | Does not accidentally grant extra quota or double-charge against semantics |

### Distinguishing "Strict" vs. "Best Effort" in Tests

If policy specifies **strict: at most 10 admissions per key on one store primary within a given interval**, concurrency tests must verify **zero 11th admissions** under the guaranteed failure model. If policy is **eventually consistent across regions**, tests should report **maximum observed overrun or overrun distribution** within tolerances rather than assuming absolute exactness.

Testing must also include **latency**, because a centralized quota store can deliver strong consistency while slowing down or crashing login under high load. Good policies balance **abuse prevention, availability, and legitimate user experience**.

## 19. Practical Case Study: Scaling Replicas Quadrupled Brute Force

**Context:** A web service stores passwords with Argon2id and unique per-account salts. Previously it ran two auth nodes, each keeping an in-RAM counter: max 5 failed logins per minute per identifier. After autoscaling to eight nodes, operators notice accounts getting brute-forced rapidly while each node's dashboard still shows "under 5/min."

The security team also discovers:

- Corporate office users occasionally get blocked by a low IP limit.
- Bots rotate IPs so IP limits fail to stop password spraying.
- When Redis errors occur, the app skips the limiter and still executes Argon2id.
- Each verify uses ~64 MiB working memory; the worker pool has no explicit concurrency cap.
- A legacy mobile endpoint bypasses the API gateway and skips the same policy.

### Analysis

1. **Per-node counters:** Effective attempts scale with node count instead of enforcing a service-wide identifier limit.
2. **IP-only blocking:** Fails against botnets/multi-account spraying while hurting NAT users.
3. **Unbounded fail-open:** Store issues strip away online protection precisely when infrastructure may already be stressed.
4. **No KDF admission cap:** Even with limiters active, concurrent bursts can exhaust Argon2id RAM.
5. **Gateway bypass:** Edge controls do not cover alternate routes reaching the same authentication logic.

### Remediation Plan

**Step 1 — Define budgets:** Design multi-dimensional policies across source, identifier, source-identifier pair, and route; benchmark thresholds and accommodate shared networks.

**Step 2 — Unify state:** Move shared buckets to an atomic store/decision service; define consistency guarantees and TTLs. For multi-region, choose centralized quotas, regional budget splits, or documented eventual consistency.

**Step 3 — Bound resources:** Cap in-flight Argon2id executions, bound queues, enforce rate limits **before the KDF**, and monitor RAM/CPU/p95.

**Step 4 — Close entry points:** Ensure web, mobile, and Internet-reachable internal login endpoints enforce equivalent protections; extract source headers only from trusted proxies.

**Step 5 — Handle store failures:** Define fail policies for login vs. recovery/MFA, add conservative local fallbacks if appropriate, alert on degraded mode, and test failover.

**Step 6 — Test and roll out gradually:** Load-test concurrent bursts, verify zero race overruns, check NAT false positives, measure valid-login impact, and canary before broad rollout.

### Discussion Questions

- Scaling from two to eight nodes while keeping an in-memory 5/min/node limiter changes the service-wide limit how? Is it guaranteed to equal exactly 40/min?
- Why is simply pointing at a shared Redis insufficient if code still runs non-atomic `GET -> SET`?
- When checking source and identifier buckets sequentially, is a request blocked by the second bucket still charged to the first? Should that be intentional?
- How can Redis failover with async replication skew quotas?
- If the system returns 429 only for real identifiers, what can an attacker infer?
- How do requests/minute limits and in-flight KDF caps solve two different resource problems?

## 20. Common Misconceptions

**"Using Redis automatically makes a rate limiter properly distributed."** No. You still need atomic decisions, proper bucket keys, TTL policies, failover handling, access controls, and multi-limit coordination.

**"Sticky sessions are enough."** No. Clients change IPs/cookies, nodes fail, or multi-region traffic shifts routing; quotas still are not globally enforced.

**"IP blocking stops credential stuffing."** No. Botnets, distributed proxies, and NAT make IP-only controls easy to evade and prone to false positives.

**"Per-account limiting alone is safest."** Not necessarily. Bots can intentionally lock victims out; multi-account spraying also escapes per-account thresholds.

**"Raise Argon2id cost high enough and rate limiting isn't needed."** False. High cost protects hashes offline, yet makes the server pay higher CPU/RAM costs under online floods.

**"Atomic Redis Lua guarantees strict global quotas across every failure."** False. Atomicity on one shard/primary does not overcome async replication lag, failovers, or multi-region partitions.

**"Returning 429 cannot leak information."** False if 429 triggers, headers, or timing differ by account existence or MFA state.

**"Always fail-open when the limiter errors so users aren't impacted."** No universal rule. Sensitive actions may require blocking or conservative degraded mode; weigh risks and resources.

**"Lower rate limits are always safer."** Not necessarily. Shared-network users, rotating-IP devices, or forgetful users get blocked; attackers can DoS victims by exhausting their buckets.

**"Metrics should include full emails for easy dashboard debugging."** Avoid this. It explodes cardinality and exposes PII when routes, regions, policy types, and outcomes suffice.

**"Rate limiters protect leaked hashes from guessing."** No. Offline attackers do not hit your API; unique salts, dedicated KDFs, and strong passwords protect stored hashes.

## 21. Implementation Checklist and Self-Check Questions

### Distributed Rate Limiting Checklist

- [ ] Policy defines **service-wide** vs. per-region/per-node limits, units, bursts, and acceptable error margins?
- [ ] All auth replicas and web/mobile/API entry points for the same action enforce the required policy?
- [ ] Buckets cover **IP/source + identifier + source-identifier pair + route** per threat model, never one signal alone?
- [ ] Identifiers are normalized consistently and keyed without exposing PII (e.g., HMAC), including non-existent accounts?
- [ ] Client IPs are verified via **trusted proxies**, never raw `X-Forwarded-For`; NAT/IPv6/botnets considered?
- [ ] Algorithm (fixed/sliding/token bucket/GCRA) matches burst/cost needs with documented semantics?
- [ ] Each bucket's check-and-update is **atomic**; multi-key checks define clear all-or-nothing vs. partial-charge policy?
- [ ] Redis Cluster hash slots, replication, failover, and multi-region consistency are understood and load-tested?
- [ ] TTLs and cardinality/memory caps prevent key-space explosion?
- [ ] **Store outage / degraded mode** policies vary by action sensitivity rather than blindly failing open?
- [ ] Limits run before the KDF with **in-flight KDF caps**, bounded queues, and CPU/RAM monitoring?
- [ ] HTTP 429/`Retry-After` and login errors prevent account enumeration while supporting legitimate users?
- [ ] Separate rate limits cover password reset, tokens/OTPs, MFA, registration, and admin credential changes?
- [ ] Telemetry excludes passwords, reset tokens, OTPs, and usernames/emails from metric labels; logs have ACLs and retention?
- [ ] Tested concurrency, multi-node, autoscale, restarts, failover, partitions, IP spoofing, NAT, IPv6, spraying, DoS, and false positives?
- [ ] Rate limiting pairs with **KDF + unique salts + strong/unique passwords + MFA/passkeys**, never treated as the sole defense?

### Self-Check Questions

1. How does running a 10 req/min limiter independently on six replicas diverge from a 10 req/min service-wide limit?
2. Why can `GET -> check -> SET` on Redis allow multiple requests to exceed a bucket?
3. How do fixed windows allow unexpected bursts across two adjacent window boundaries?
4. In a token bucket, how do `capacity` and `refill rate` independently govern bursts and sustained rates?
5. Why must source and identifier limits be combined to counter both single-account brute force and password spraying?
6. If non-existent accounts have no bucket while real accounts return 429 after several tries, what leaks?
7. Why is `X-Forwarded-For` untrusted by default, and what challenges do NAT/IPv6 pose for IP limiters?
8. When regions use separate Redis stores with async replication, can strict global quotas hold across every partition?
9. How do fail-open, fail-closed, and local fallback differ when the quota store is unavailable?
10. If one Argon2id verification uses 64 MiB working memory, at least how many MiB do 100 concurrent verifications need before overhead?
11. Why cap **in-flight KDFs** even when a per-minute rate limit is already in place?
12. In a multi-key limiter, if the IP bucket is deducted first and the identifier bucket rejects, how should the policy describe partial deduction?
13. Does rate limiting force an **offline** attacker with a stolen password hash table to make fewer guesses? Which defense layer handles that?
14. Which metrics would you track to confirm the limiter is effective without falsely blocking shared-network users?

**Remember:** Distributed rate limiting requires **explicit quota policies, intentionally shared or partitioned state, atomic updates, accurate actor keys, failure handling, and measured multi-node/multi-region variance**. For login, combine multi-dimensional limits, anti-enumeration, and **concurrent KDF caps** so Argon2id/scrypt/bcrypt/PBKDF2 cannot be turned into resource exhaustion vectors. Online limits complement password KDFs with unique salts, strong/unique passwords, MFA/passkeys, and safe account recovery.
