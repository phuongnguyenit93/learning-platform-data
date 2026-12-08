# Fixed-Window Rate Limiting

## Lesson Objectives

**Fixed-window rate limiting** is an application pattern using Redis to limit the number of requests from a subject within defined time intervals. For example, an API allows at most **5 requests per 60 seconds** per API key; the sixth request in the same window receives HTTP `429 Too Many Requests`.

This lesson belongs to the **Application Patterns** chapter of the **DATABASE_ENGINE_KEY_VALUE_REDIS** module. Redis is used as a key-value data system featuring String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, and clustering; here we use a **String holding a counter**, atomic operations via Lua, and **TTL** to automatically clean up state. Java examples use Spring Data Redis; the operations section also covers Redis Cluster, failover, and performance metrics.

After completing this lesson, you will be able to:

1. Explain how time is divided into buckets, how keys are computed, how requests are counted, and how quota reset time is determined.
2. Identify bugs when using `GET`/`INCR`/`EXPIRE` across separate commands and build **atomic** operations.
3. Implement a fixed-window limiter using Lua, Redis Strings, and a Java client.
4. Analyze the **boundary burst** drawback and differences compared to sliding windows or token buckets.
5. Choose appropriate identity, scope, keys, TTL, Redis failure-handling strategy, HTTP `429` responses, and metrics.
6. Test concurrency, window transitions, clock drift, and Redis failover before deploying to production.

## 1. What Is a Fixed Window?

Suppose the system has a policy:

> Each user may send at most **5** requests to the OTP-sending endpoint in **each UTC minute**.

Time is split into consecutive intervals, **aligned to a shared clock**: 12:00:00–12:00:59.999, 12:01:00–12:01:59.999, and so on. Within each window, the application maintains an independent counter for one identity and one policy.

```text
Window A: 12:00:00.000 → 12:00:59.999      quota = 5
  12:00:10  request 1  → allowed, count=1
  12:00:20  request 2  → allowed, count=2
  12:00:30  request 3  → allowed, count=3
  12:00:40  request 4  → allowed, count=4
  12:00:50  request 5  → allowed, count=5
  12:00:55  request 6  → rejected, HTTP 429

Window B: 12:01:00.000 → 12:01:59.999      quota = 5
  12:01:01  request 1  → allowed, count=1
```

Given Unix epoch time in milliseconds and window length `W` (ms):

\[
\text{windowId}=\left\lfloor\frac{\text{epochMillis}}{W}\right\rfloor
\]

\[
\text{windowStart}=\text{windowId}\cdot W,\qquad
\text{windowEnd}=(\text{windowId}+1)\cdot W
\]

The Redis key can be `rl:v1:otp:actor-27:29832001`, whose segments are namespace, policy version, endpoint group, stable actor ID, and `windowId`. Each window uses a **new key**, so there is no need to reset the old window's counter at the exact minute rollover. TTL automatically cleans up keys that are no longer needed.

**Be careful not to confuse two algorithms:**

- **Epoch-aligned fixed window:** windows 12:00:00–12:00:59.999 and 12:01:00–12:01:59.999 are predetermined. This is the algorithm covered in this lesson.
- **Window starting from the first request:** when the key is absent, set a 60-second TTL and treat the 60 seconds after the first request as one cycle. This also uses counter + TTL, but **does not** have epoch-aligned window boundaries; name and test according to the chosen rule.

### 1.1. Request Acceptance Rules

Let `L` be the maximum quota. In a bucket with counter `c`:

- If `c < L`: increment counter to `c + 1`, **allow** the request, and report remaining as `L - (c + 1)`.
- If `c >= L`: **reject**, do not increment the counter, and keep the TTL unchanged.
- When time moves into a new bucket: compute a **different key** and start counting from zero.

Policies that reject yet still increment the counter also exist to measure attempts; however, spam can inflate the number drastically. The examples in this lesson choose **not to increment the counter for blocked requests** and track blocks via a separate metric.

### 1.2. An Important Limitation: Boundary Burst

A fixed window does not strictly limit requests within **every rolling 60-second interval**. With `L = 5`, an actor can send 5 requests at the end of window A and 5 requests at the start of window B:

```text
12:00:58   ● ● ● ● ●   (5 requests allowed in window A)
12:01:01   ● ● ● ● ●   (5 requests allowed in window B)

             10 requests within ~3 seconds
```

This is a *boundary burst*, a **by-design** limitation rather than Redis miscounting. Over a brief span across the boundary, traffic can approach `2L`. If the business requires smoothing traffic, choose a sliding window, token bucket, or an additional short-term limit.

## 2. Request Architecture and Decision Path

```mermaid
flowchart TD
    C["Client"] --> G["API Gateway / Java API"]
    G --> ID["Identify actor and policy"]
    ID --> KEY["Compute windowId and Redis key"]
    KEY --> LUA["Redis EVAL/Lua: check + increment counter"]
    LUA --> OK{"Allowed?"}
    OK -->|"Yes"| S["Forward request to business handler"]
    OK -->|"No"| R["HTTP 429 + Retry-After"]
    S --> RESP["Business HTTP response"]
```

**A limiter only protects the exact group defined by the key.** For example, a login endpoint should consider multiple scopes: per account, per IP/device, per tenant, or total requests on a route. A check keyed only by user ID cannot prevent an actor from creating thousands of different user IDs to bypass the quota. Each scope may require **a separate policy**.

Choose identities carefully:

| Identity | Commonly Used For | Risk If Chosen Poorly |
| --- | --- | --- |
| Authenticated User ID | User APIs | Cannot be applied before login. |
| API key ID (identifier, not secret) | Partner APIs | Partners create multiple keys to bypass quota if policy does not aggregate by account. |
| Tenant ID | Limiting total customer load | One user can exhaust the entire tenant's quota. |
| IP from trusted reverse proxy | Public/unauthenticated endpoints | Shared NAT IPs; `X-Forwarded-For` spoofing if trusting Internet headers blindly. |
| Tenant + route pair | Business resource allocation | High key cardinality if route includes dynamic path IDs. |

**Never** use IP addresses from unverified `X-Forwarded-For` headers; only interpret this header after configuring a trusted proxy chain properly. Do not put API tokens, emails, or sensitive data directly into Redis keys/logs. Use normalized actor codes or suitably hashed identifiers. Routes should be **fixed policy names** like `send-otp`, not raw client-controlled paths.

## 3. Why Must Incrementing the Counter Be Atomic?

A naive implementation:

```text
value = GET key            # sees 4
if value < 5:
    SET key value + 1      # writes 5
    allow()
else:
    deny()
```

Two instances A and B can both read `4`, both write `5`, and both return `allow`. Allowed requests increase by 2 even though only 1 quota unit remained.

You might replace this with `INCR` because **each individual INCR command is atomic**, yet two separate commands still leave a failure gap:

```text
count = INCR key
if count == 1:
    EXPIRE key 60
return count <= limit
```

If the process crashes after the first `INCR` and before `EXPIRE`, the key may **never expire**. Calling `EXPIRE 60` on every request makes expiration slide with the last request, breaking the policy. Moreover, a `60`-second expiry from the **first request** is not a minute-aligned fixed window.

`MULTI/EXEC` can group Redis commands, but a simple transaction without conditional branching on current values cannot easily handle both quota checks and TTL. `WATCH` + retries can implement optimistic transactions, but add round trips and contention on hot keys. For a single counter key, **Lua** is a clean choice: read state, decide, increment, and set TTL in one atomic execution on the Redis node.

**Atomicity boundary:** Lua guarantees the script's Redis operations are not interleaved with other Redis commands on the same server. It **does not** make the HTTP request and business transaction commit atomically with Redis; if the limiter allows a request and the downstream service later errors, the quota token may still have been consumed. Document that the quota counts **accepted attempts**, not necessarily successful business transactions.

## 4. Concurrency-Safe Redis String + Lua Design

### 4.1. Choosing Key and TTL

With window `W = 60,000 ms`:

```text
key = "rl:v1:send-otp:" + actorId + ":" + floor(epochMillis / 60000)
limit = 5
ttlWhenCreated = 120000 ms
```

**Why is TTL `2 × W` instead of `W`?** Buckets are calculated from UTC time, so a first request can arrive at second 55 of the minute. If the TTL were only 1 second or 5 seconds and the key expired **before that minute ended**, the counter could reset, allowing the quota to be exceeded **within the exact same bucket**. Setting TTL to `2W` from initial creation keeps the key alive through the rest of the window even when created near the start, and cleans it up at most one to two windows later.

A TTL longer than the window length **does not bleed quota into the next window**, because the key already includes `windowId`. More concurrent keys stay alive, so account for memory. This assumes API instances have synchronized clocks and **do not route requests into far-stale buckets**. If clock skew exceeds expectations, violations or split quotas can still occur; section 7 addresses this.

You can replace `2W` with an absolute expiry timestamp `endOfWindow + safetyBuffer` if all nodes share a clock standard and reliable expiry calculation. However, a relative `2W` TTL is simpler and reduces sensitivity to time drift between Redis and the application on expiration commands.

### 4.2. Lua Script

The script below is **an atomic rate-limit decision**. The client computes the bucket key first; the script takes exactly one Redis key, quota limit, and TTL:

```lua
-- KEYS[1]: rl:v1:send-otp:<opaqueActorId>:<windowId>
-- ARGV[1]: limit (positive integer)
-- ARGV[2]: ttlMs (>= 2 * windowMs)
local limit = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[2])

if not limit or limit < 1 or not ttlMs or ttlMs <= 0 then
    return redis.error_reply('invalid limiter configuration')
end

local current = tonumber(redis.call('GET', KEYS[1]) or '0')

if current >= limit then
    -- Do not increment counter or extend TTL once quota is exhausted.
    return {0, 0, current}
end

local nextCount = redis.call('INCR', KEYS[1])

if nextCount == 1 then
    redis.call('PEXPIRE', KEYS[1], ttlMs)
end

return {1, limit - nextCount, nextCount}
```

The return format is `{allowed, remaining, count}`, where `allowed = 1` means proceed and `allowed = 0` means blocked. Every request hitting Redis runs the script against **the exact actor/policy/bucket key**, regardless of how many gateway instances exist.

Example with `limit = 3`:

| Call in Bucket | Before | Lua Output | Counter After | API |
| --- | ---: | --- | ---: | --- |
| 1 | No key | `{1, 2, 1}` | 1 | Allowed |
| 2 | 1 | `{1, 1, 2}` | 2 | Allowed |
| 3 | 2 | `{1, 0, 3}` | 3 | Allowed |
| 4 | 3 | `{0, 0, 3}` | 3 | HTTP 429 |
| 5 | 3 | `{0, 0, 3}` | 3 | HTTP 429 |
| Start of new bucket | New key | `{1, 2, 1}` | 1 | Allowed |

**Operational note:** there is only **one key** in the script, so Redis Cluster can route it to the shard holding that key. If you later expand the script to multiple keys, all keys must be declared in `KEYS` and reside in the same hash slot; do not rely on dynamically constructing keys inside the script outside that list. Avoid forcing all identities into one shared hash tag, as that will overload a single shard.

The script assumes the namespace is not shared with non-numeric data. If another process creates the same key with a non-integer string, `INCR` errors; treat that as a data/configuration error and emit a metric. Limiter keys must be exclusively managed by the limiter.

### 4.3. Testing with redis-cli

Save the script above as `fixed-window.lua` in your practice environment, then run:

```bash
# The values below are only examples for a fixed bucket.
redis-cli --eval fixed-window.lua \
  rl:v1:send-otp:actor27:29832001 , 3 120000

# Run multiple times with the same key to observe allow/deny.
redis-cli --eval fixed-window.lua \
  rl:v1:send-otp:actor27:29832001 , 3 120000

# Inspect the value and TTL.
redis-cli GET rl:v1:send-otp:actor27:29832001
redis-cli PTTL rl:v1:send-otp:actor27:29832001
```

The comma in `redis-cli --eval` separates `KEYS` and `ARGV`. Running via CLI like this demonstrates **the same bucket**; in a real application **do not hardcode** `windowId`, derive it from UTC time instead.

On Redis instances configured with TLS/ACL, add the appropriate authentication flags. Never hardcode passwords in shell commands or example files. With Spring Data Redis, the script can be loaded and invoked via `RedisScript`; the application does not need to resend the full Lua text on every request if the driver supports SHA/script caching.

## 5. Java Implementation with Spring Data Redis

Example for Java 17+ and Spring Data Redis. Every API instance must share the same `limit` and `windowMs` per policy, synchronized UTC clocks, and the same `actorId` derivation rule. `actorId` in the example is an **authenticated/normalized opaque ID**, not a secret token or email.

### 5.1. Decision Service (Allow or Reject)

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class FixedWindowRateLimiter {
    // Same content as the Lua script in section 4.2.
    private static final String LUA = """
        local limit = tonumber(ARGV[1])
        local ttlMs = tonumber(ARGV[2])
        if not limit or limit < 1 or not ttlMs or ttlMs <= 0 then
            return redis.error_reply('invalid limiter configuration')
        end
        local current = tonumber(redis.call('GET', KEYS[1]) or '0')
        if current >= limit then
            return {0, 0, current}
        end
        local nextCount = redis.call('INCR', KEYS[1])
        if nextCount == 1 then
            redis.call('PEXPIRE', KEYS[1], ttlMs)
        end
        return {1, limit - nextCount, nextCount}
        """;

    private static final long LIMIT = 5L;
    private static final long WINDOW_MS = 60_000L;
    private static final long COUNTER_TTL_MS = 2 * WINDOW_MS;

    private final StringRedisTemplate redis;
    private final Clock clock;
    private final DefaultRedisScript<List> script;

    public FixedWindowRateLimiter(StringRedisTemplate redis) {
        this.redis = redis;
        this.clock = Clock.systemUTC();
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(LUA);
        this.script.setResultType(List.class);
    }

    public RateLimitDecision checkSendOtp(String opaqueActorId) {
        Objects.requireNonNull(opaqueActorId, "opaqueActorId");
        // In a real application: actorId must be authenticated and bounded in format/length.
        long nowMs = clock.millis();
        long bucket = Math.floorDiv(nowMs, WINDOW_MS);
        long msUntilReset = WINDOW_MS - Math.floorMod(nowMs, WINDOW_MS);

        String key = "rl:v1:send-otp:" + opaqueActorId + ":" + bucket;
        List<?> result = redis.execute(
            script,
            List.of(key),
            Long.toString(LIMIT),
            Long.toString(COUNTER_TTL_MS)
        );

        if (result == null || result.size() != 3) {
            throw new IllegalStateException("Invalid Redis limiter response");
        }

        boolean allowed = ((Number) result.get(0)).longValue() == 1L;
        long remaining = ((Number) result.get(1)).longValue();
        long currentCount = ((Number) result.get(2)).longValue();

        return new RateLimitDecision(
            allowed, LIMIT, remaining, currentCount, msUntilReset
        );
    }

    public record RateLimitDecision(
        boolean allowed,
        long limit,
        long remaining,
        long count,
        long msUntilReset
    ) {
        public long retryAfterSeconds() {
            return Math.max(1L, (msUntilReset + 999L) / 1000L);
        }
    }
}
```

In a Spring Controller or filter, extract the identity from the authentication context and call `checkSendOtp` **before executing the OTP-sending action**. Never rely on an arbitrary ID declared by the client if the policy must prevent abuse. If rejected, return HTTP `429` and `Retry-After`; if allowed, let the request proceed.

`msUntilReset` is calculated from **the check start time**, not the Redis key's TTL. Because the key is retained past the window for delayed cleanup, `PTTL` **is not Retry-After**. Several milliseconds may elapse while handling the request; you can recompute remaining time from the clock before emitting the response for more accurate UX.

Spring Data Redis can send script digests efficiently via SHA when appropriate. If Redis restarts or switches nodes and loses its script cache, the client must reload it; the sample code uses the `RedisScript` API rather than calling `EVALSHA` manually without fallback.

### 5.2. Building the HTTP Response

Illustrating a 5/minute limit on the sixth request:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 12
Cache-Control: no-store

{"error":"rate_limit_exceeded","message":"Too many requests"}
```

`Retry-After` can be the number of seconds to wait (a positive integer rounded up), or a valid HTTP-date format. Some APIs also include headers describing limit/remaining/reset per published contracts. Keep the semantics of quota, route, scope, and reset consistent; never leak actor IDs, tokens, or internal details in headers or bodies.

**Distinguish business rejections from errors:** HTTP `429` means **quota exhaustion has been confirmed**. If Redis times out or a script errors, you cannot conclude the caller exceeded the limit; policy determines infrastructure error handling (section 7), which should normally emit dedicated telemetry or return HTTP `503 Service Unavailable` in fail-closed mode.

### 5.3. Multiple Limits on the Same Request

A sensitive endpoint may require simultaneous policies: `5/minute per user`, `30/minute per IP`, and `1000/minute per tenant`. Running three independent Lua scripts means:

- One policy can deduct quota before another policy rejects.
- This is a **best-effort** design; do not promise "quota on other policies will not be deducted if the final request is blocked."

If **all-or-nothing** semantics are required, design an atomic operation across all involved policies (Lua with all keys in the same hash slot, or another coordination mechanism). Redis Cluster **does not support atomic Lua execution across multiple hash slots**, so avoid promising multi-dimensional atomicity when keys span multiple shards. In practice, many gateways accept independent quota deductions and document the counting rules clearly.

## 6. Comparison with Other Rate-Limiting Algorithms

| Algorithm | Memory and Computation | Pros | Limitations |
|---|---|---|---|
| **Fixed window counter** | One counter key per scope/bucket; O(1) per request | Simple, fast, low cost | Burst up to ~`2L` at boundaries; depends on clock/buckets |
| Sliding window log | Stores each request's timestamp, typically Sorted Set | More accurate across every sliding interval | Higher memory and operation cost; must trim timestamps |
| Sliding window counter | Combines current/previous window counts with weights | Smoother than fixed window, small memory | Approximate; has error near boundaries |
| Token bucket | Stores token count and last refill timestamp | Allows controlled bursts, refills tokens gradually | Requires time math and refill/capacity tuning |
| Leaky bucket | Models outflow pace / queue | Smooths processing rate | Adds latency, backlog, and drop policies |

**When is a fixed window suitable?** Simple quota policies like requests per minute/hour where boundary bursts are acceptable, minimal state is desired, and observability needs to be straightforward. If the goal is never exceeding 100 requests in **any** 60-second span, pick a sliding window or another algorithm delivering that guarantee.

With multi-interval limits, such as 5 requests/second **and** 100 requests/minute, combining policies reduces boundary bursts, but you must explicitly document check ordering and independent quota deduction behavior.

## 7. Correctness Across Multiple Instances, Clock Skew, and Redis Failures

### 7.1. Distributed Applications and Clock Skew

All instances sharing the same actor + policy + `windowId` must target **the same key** in Redis. Redis serializes script execution on the primary owning the key, so 100 instances do not create 100 separate local counters.

However, if app A thinks the time is **12:00:59.900** while app B sees **12:01:00.200**, the two instances hit two different buckets for nearly simultaneous requests. That opens a window for unexpected bursts. Therefore:

- Synchronize app/server clocks via standard time sync (NTP or equivalent) and monitor clock drift.
- Use UTC epoch and integer division; never use local time zones, daylight saving transitions, or unstable formatting to derive buckets.
- Keep `WINDOW_MS` and policy versions uniform across rollouts. Changing quotas or window lengths mid-period requires a migration plan.
- When a single centralized time source is needed, consider Redis `TIME` or a canonical gateway clock; note the extra round trip or impact on key computation and Redis Cluster routing. Never call an external time source and assume every request shares an exact absolute instant.

### 7.2. Failover, Replication, and Quota Durability

Redis provides replication and Redis Cluster/Sentinel for availability, but replication in many setups is **asynchronous**. If a primary accepts counter updates and fails over before replicas receive them, the new primary may lack recent increments, thereby **allowing over-quota traffic** in the current window.

An atomic Lua script **does not** guarantee counters survive all failures, and TTL/RDB/AOF do not mean counts are durably committed on every response. Redis `WAIT` can wait for replica acknowledgments in certain situations, yet it does not make the system strongly consistent or eliminate all data-loss cases.

If rate limiting is a standard load-protection layer, brief quota drift during failover may be acceptable. If limits tie directly to money, contracts, or legal compliance, **best-effort Redis fixed-window limiting** must be replaced or backed by a suitably durable and consistent store.

### 7.3. Redis Connection Loss: Fail-Open or Fail-Closed?

| Strategy | Behavior | Suitable For |
|---|---|---|
| **Fail-open** | Requests still pass when Redis errors | Standard endpoints prioritizing availability; must have other DB protections |
| **Fail-closed** | Reject / return `503` when Redis errors | Sensitive endpoints with high abuse impact; accepts reduced availability |
| **Temporary local fallback** | Each instance counts in local memory | Maintains approximate limiting; quota is no longer global across instances |

Never silently turn all Redis errors into `429`, because the system cannot prove quota was exhausted. With fail-open, protect the backend using timeouts, circuit breakers, concurrency caps, queues/backpressure, or WAF/gateway limits. With fail-closed, legitimate users can be impacted during Redis outages; choose according to product goals.

### 7.4. Key Cardinality and Memory

Each actor-policy creates at most roughly two adjacent keys in steady state when TTL is `2W` and usage is regular. Key count scales with active identities/policies, so an attacker sending random identities can fill Redis even if each key holds only a small integer.

Operational safeguards:

- Only create keys for authenticated identities or after an appropriate abuse-filtering layer; normalize key values.
- Configure `maxmemory` and monitor `used_memory`, `evicted_keys`, and rejected connections; do not blindly use `allkeys-lru` if losing counters lets traffic bypass quotas.
- Consider a dedicated Redis instance for limiters so eviction does not affect sessions, Streams, or business state.
- Bound actor ID length, policy count, and route cardinality; never derive new policies from raw URL paths.
- If keys are evicted early or lose their TTL, the limiter can recreate counters in the same bucket, granting extra requests; treat this as an alert-worthy anomaly.

In Redis Cluster, a key maps to one slot; grouping identities under a shared hash tag can overload a single shard even when the cluster has many nodes. A single ultra-hot actor still hits one counter key, experiencing script serialization and single-node latency; stress-test using realistic identity distributions.

### 7.5. Timeout After Script Execution

Scenario: the client sends the script, Redis increments the counter and returns allowed, but the connection drops before the client receives the response. If the client retries the script, **the same HTTP request can consume quota twice**. This is not a bug in `INCR`; Redis cannot know two calls represent the same business request.

If each request ID must consume at most one quota unit, design **idempotency**: store the request ID marker atomically alongside the check-and-increment (in one slot on Cluster) with an appropriate TTL, accounting for retries, extra memory, and replay risk. Never blindly replay Lua on timeout and assume the outcome remains exact. For best-effort limiters, occasional double-counting may be accepted and tracked via retry metrics.

## 8. Observing Performance and Correctness

Before rollout, set up dashboards and logs capturing **policy ID, window, allow/deny outcome, Redis duration, and error type**, while avoiding logging sensitive identities.

| Metric | What to Track |
|---|---|
| `rate_limit_allowed_total` | How many requests were allowed, by policy/route |
| `rate_limit_denied_total` | `429` rate by policy, abuse trends |
| `rate_limit_redis_errors_total` | Timeout/script/connection errors and fail-open/closed branches |
| `rate_limit_check_duration_seconds` | Check latency p50/p95/p99 |
| `rate_limit_fallback_total` | Frequency of local fallback or pass-through due to Redis errors |
| `rate_limit_clock_skew_ms` | Clock drift between nodes |
| `used_memory` / `evicted_keys` | Risk of keys being evicted before bucket ends |
| `connected_clients` / `rejected_connections` | Redis connection capacity and pressure |
| Redis `INFO commandstats` | Command/script load by type where available |
| Backend QPS / error / saturation | Whether the limiter actually reduces downstream pressure |

Distinguish requests blocked **by policy** from infrastructure errors. A spike in `429`s is not necessarily an outage if the API is under abuse; however, an unexpected `429` surge right after a config change may indicate broken keys or clock skew.

Never run `KEYS *` to list all rate-limit keys in production. If key sampling is needed for investigation, use bounded `SCAN` and keep in mind its output is not a consistent snapshot while keys change.

### 8.1. Troubleshooting Runbook

**Persistent 429s even after entering a new minute:** Check whether keys include a fresh `windowId`, UTC timestamps, policy version, clock skew, or whether a sliding TTL from the first request was accidentally used instead of epoch buckets.

**Same actor allowed more than quota within one bucket:** Verify all instances share the same Redis and identity derivation, scripts are atomic, keys are not evicted/expired early, failovers did not drop counters, and multiple independent clusters are not in play.

**Redis slows down under rising traffic:** Check hot identities, network RTT, single-threaded CPU execution on the key's owning node, script size, key cardinality, TLS/client pool, and Redis `SLOWLOG` per the runbook. Do not "fix" it by removing atomicity or moving counters local without changing the contract.

**Legitimate requests rejected after timeouts:** Check whether scripts are retried for the same request; consider request idempotency or clarifying that quota counts attempts received by Redis.

**Growing memory usage:** Measure active identities and live buckets; confirm the `2W` TTL is set only on creation and not refreshed endlessly, and review policy cardinality and actor identifiers.

## 9. Independent Algorithm Testing

A small test suite should cover both normal and contested conditions:

| Case | How to Test | Expected Result |
|---|---|---|
| 1 request | Key does not exist | Allowed, counter=1, remaining=L−1, TTL set |
| At limit | Call exactly L times for the same key | All L allowed, final remaining=0 |
| Over limit | Call L+1th time | Denied, counter remains L, TTL **unchanged** |
| Concurrency | 100–1,000 requests for same actor/bucket across instances | **At most L** allowed when Redis is healthy, sharing the key without counter loss |
| Different identities | Two different actors, same policy/bucket | Two isolated counters |
| Different policies | Same actor, different policies | Separate quotas if designed that way |
| Bucket rollover | Same actor, move from end of minute to start of next | First request of new bucket is allowed |
| Boundary burst | Send L at end of bucket A, L at start of B | Up to ~2L allowed within seconds; documented clearly |
| TTL | Create keys at start, middle, and end of bucket | Never expires mid-valid bucket; old keys cleaned up lazily |
| Clock skew | Skew two instances across a boundary | Detect split-bucket behavior; measure and fix time sync |
| Redis disconnect | Disconnect Redis in staging | Fail-open/closed per published policy, never fake 429 |
| Failover | Switch primary in staging | Measure errors, latency, counter loss, and guarantee bounds |
| Timeout/retry | Drop connection after Redis applies script | Identify double-deduction risk |
| High cardinality | Many new identities | Measure memory, latency, and abuse protections |

Note: **do not run high-load tests against production**. Fault/failover tests must run in staging or authorized environments with non-sensitive data.

### 9.1. Step-by-Step Lab Exercise

**Context:** Design a limit of `L = 10` requests per `W = 60` seconds for `POST /api/otp/send`. The application has two Java instances sharing Redis behind a reverse proxy.

1. Identify reliable identities (authenticated account ID, or a supplemental pre-login IP policy), route policy, and key namespace. Explain why unverified `X-Forwarded-For` must not be used.
2. Compute `windowId` using Unix epoch milliseconds. Create the Lua script from section 4 and invoke it via `RedisScript`. Use `PX/PEXPIRE` with `2W` to auto-clean buckets.
3. Send 10 requests in the same bucket: record `allowed` and `remaining`. Send the 11th request: receive 429 and `Retry-After` until the window boundary.
4. Send 100 concurrent requests from two instances for **the same actor and bucket**. Prove allowed requests do not exceed 10 under healthy Redis conditions.
5. Send 10 requests in the last 2 seconds of a minute and 10 requests in the first 2 seconds of the next minute. Observe the **boundary burst** and explain why the algorithm is still functioning as designed.
6. Simulate a Redis timeout, verify your chosen fail-open/closed behavior, and measure backend impact. Simulate retrying the same HTTP request to observe double-deduction risk.
7. Measure `used_memory`, `evicted_keys`, Redis latency, and 429s across many actors; document alert thresholds and when to switch algorithms if stricter anti-burst guarantees are required.

**Pass criteria:** keys reflect actor/policy/bucket; first 10 requests allowed, 11th denied; concurrency test never exceeds quota within one bucket; TTL exists and is not extended on denials; `Retry-After` is computed from reset time rather than `PTTL`; understands impacts of clock skew, boundary bursts, Redis failures, and failovers.

### 9.2. Self-Check Questions

1. Why is an atomic `INCR` still insufficient if `EXPIRE` runs as a separate command?
2. If a key is created at second 55 of a minute, how does a 5-second TTL differ from a 120-second TTL?
3. Why is `windowId` needed in the key if a TTL is already set?
4. When returning 429, why is a key's `PTTL` not the time until new quota becomes available?
5. Two instances both see counter=4 and quota=5; why can `GET` then `SET` allow both?
6. How many requests can a boundary burst allow near the border of two buckets when the limit is L?
7. What changes when two API instances have clocks skewed by a few seconds?
8. When a Redis failover drops a few counter updates, can strict absolute quotas still be promised?
9. Distinguish fail-open and fail-closed; which endpoints suit each option?
10. When re-calling a script after a timeout, why can one HTTP request cost two quota units?
11. What must be added if a single request must simultaneously satisfy both user and tenant quotas?
12. When are sliding windows or token buckets more suitable than fixed windows?

## References

- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): atomic counters, rate-limiter patterns, and TTL risks.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/) and [PEXPIRE](https://redis.io/docs/latest/commands/pexpire/): key expiration and time units.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): Lua scripting, script keys, and atomic execution.
- [Redis — Redis programmability](https://redis.io/docs/latest/develop/programmability/): Lua scripts, functions, and execution model.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, key tagging, and multi-key limits.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): impact of `maxmemory`/eviction on counters.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replicas and failover conditions.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): integrating `RedisScript`/Lua in Java applications.
- [MDN — 429 Too Many Requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429): semantics of HTTP 429 and `Retry-After`.
