# Sliding Window and Token Bucket Rate Limiting with Redis

## 1. Why Does an Application Need Rate Limiting?

In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, Redis is used as a high-speed key-value data store with `String`, `Hash`, `Set`, `Sorted Set`, `Streams`, TTL, persistence, replication, and clustering. Beyond caching, Redis is well suited for **coordinating request quotas across multiple application instances**. A Java/Spring API may run behind a load balancer with dozens of replicas; each instance counting in its own memory cannot see requests served by other instances. Redis allows instances to update centralized quota state via atomic operations.

For example, a search API has a limit of 60 requests/minute/user, while an OTP-sending API allows only 5 calls/10 minutes/account. When traffic exceeds the threshold, the system needs to respond early instead of continuing to call the database or paid messaging services.

**Rate limiting** is the decision of *whether to accept additional units of work at the current moment* according to a quota policy. Goals may include:

- Protecting databases, Redis, external APIs, and workers from traffic spikes.
- Ensuring fairness across users, tenants, or service consumer groups.
- Reducing password brute-forcing, OTP spam, resource abuse, or runaway costs.
- Enforcing temporary quotas by endpoint, tenant, IP, or resource consumption level.
- Keeping service latency and error rates within bounds under high traffic.

Two common algorithms have distinct properties:

1. **Sliding window:** limits the number of requests within *any continuous time interval* of length `W`.
2. **Token bucket:** allows bursts up to `B` tokens while refilling tokens at rate `r`.

After this lesson, learners can choose an algorithm per business needs, design properly scoped Redis keys, use Lua for atomic checks and updates, integrate a Java client, return appropriate HTTP `429` responses, and test load, race conditions, replication, and failover.

## 2. Defining the Policy Before Writing the Algorithm

Before choosing Redis commands, fully specify:

| Component | Design Question | Example |
|---|---|---|
| **Principal (identity)** | Who are we counting for? | Authenticated user, tenant, API key, IP from trusted proxy |
| **Scope** | Which APIs are grouped together? | `POST /orders`, all search endpoints, entire tenant |
| **Cost unit** | How many units does each request cost? | Light read = 1 token, heavy query = 5 tokens |
| **Threshold** | How many requests or tokens? | 60 requests/60 seconds; 10-token bucket |
| **Behavior when exhausted** | What to return and when to retry? | `429 Too Many Requests` with `Retry-After` |
| **Consistency scope** | Do all instances share one limit or local quotas? | Entire deployment region, per tenant, per cluster |
| **When Redis fails** | Temporarily allow, reject, or use fallback counter? | Decide based on endpoint risk level |

IP-based rate limits must account for NAT: multiple users sharing an IP can affect one another. When reading `X-Forwarded-For`, only trust headers supplied by a verified, properly configured trusted reverse proxy/gateway; direct clients can spoof this header.

Do not place raw access tokens, emails, phone numbers, or personal data into key names or metrics. For tenant or principal IDs, use verified internal identifiers, optionally combined with prefixes and hashes when needed.

Example key names, intentionally using separate namespaces for the two algorithms:

~~~text
rl:sw:v1:tenant-17:user-42:search
rl:tb:v1:tenant-17:user-42:checkout
rl:sw:v1:tenant-17:ip-hash-9a8b:login
~~~

Keys for independent tenants or users should be distributed evenly across Redis Cluster. Do not attach a `{tenant-17}` Redis Cluster hash tag to every key of a tenant unless multi-key atomic operations are needed: doing so can concentrate a large tenant's entire quota traffic onto one shard.

## 3. Fixed Windows and Boundary Limitations

A simple counting approach uses `INCR` on keys containing time buckets:

~~~text
rl:fixed:user-42:minute-100  -> 60
rl:fixed:user-42:minute-101  -> 1
~~~

When the first request of each minute arrives, a new bucket with a TTL is created. This saves memory, but introduces **boundary bursts**. If the limit is 60 requests/minute:

~~~text
12:00:59.900   receives 60 requests at the end of minute 12:00
12:01:00.100   receives 60 requests at the start of minute 12:01
               └─> 120 requests within roughly 200 ms
~~~

Each calendar minute individually looks "valid," yet the goal of controlling **rate over every 60-second span** is violated. For workloads needing strict limits over rolling time spans, use a **sliding window log**; for flows allowing bursts up to a defined capacity, use a **token bucket**.

## 4. Sliding Window: Counting Requests Over a Continuous Interval

### 4.1. Definition and Formula

Let:

- `N`: maximum number of requests.
- `W`: window length in milliseconds.
- `t`: timestamp of the request being evaluated.

Consider **accepted** requests whose timestamps fall within:

\[
(t-W,\;t]
\]

A new request is accepted only when:

\[
\operatorname{count}(t-W,\;t] < N
\]

Example: `N = 5`, `W = 10 seconds`. Five requests were accepted at `0s, 1s, 2s, 3s, 9s`. A request at `9.5s` is rejected because five requests already exist in the past 10 seconds. At exactly `10s`, the request at `0s` is no longer in `(0s, 10s]`, so a new request can be accepted.

If rejecting at `9.5s`, the earliest wait time computed from the oldest request remaining in the window is `10 - 9.5 = 0.5 seconds`. That forms the basis for `Retry-After`.

### 4.2. Using a Redis Sorted Set to Store a Sliding-Window Log

One `Sorted Set` key stores **one member per accepted request**:

| Property | Redis Representation | Meaning |
|---|---|---|
| Key | `rl:sw:v1:tenant-17:user-42:search` | Principal + scope |
| Score | Millisecond timestamp | Timestamp when accepted into the window |
| Member | Unique attempt ID | Distinguishes requests arriving in the same millisecond |
| Key TTL | Roughly `W` plus a small margin from last accepted request | Cleans up state after no requests are accepted for a while |

Corresponding operations:

1. `ZREMRANGEBYSCORE key -inf (t-W)`: remove requests that have exited the window; inside Lua, a closed range `-inf` to `t-W` removes items right on the boundary.
2. `ZCARD key`: count requests still active.
3. If `count < N`, `ZADD key NX t uniqueAttemptId`: record the new request.
4. `PEXPIRE key ...`: clean up the key after no more requests are accepted; when rejected, no need to extend TTL.

The key requirement is that **check and update must be atomic**. If Java instances A and B both read `ZCARD` = `4` and both call `ZADD`, both could be admitted even with limit = 5. A Lua script executes the full sequence on one Redis node, preventing this race.

### 4.3. Lua Sliding Window: Atomic Decision and Recording

The following script accepts a single `KEYS[1]`, making it compatible with both standalone Redis and Redis Cluster (routing the script to the primary owning the slot). Time is read from Redis `TIME` to reduce clock skew between Java instances.

~~~lua
-- KEYS[1]: ZSET key for principal + scope
-- ARGV[1]: limit N, positive integer
-- ARGV[2]: windowMs W, positive integer
-- ARGV[3]: attemptId, unique per evaluation
-- Output: {allowed, remaining, retryAfterMs}
-- allowed = 1 accepted, 0 over limit, -1 attemptId already exists.

local key = KEYS[1]
local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local attemptId = ARGV[3]

if not limit or limit < 1 or limit ~= math.floor(limit)
   or not windowMs or windowMs < 1 or windowMs ~= math.floor(windowMs)
   or not attemptId or attemptId == "" then
  return redis.error_reply("INVALID_RATE_LIMIT_ARGUMENTS")
end

local currentTime = redis.call("TIME")
local nowMs = tonumber(currentTime[1]) * 1000
  + math.floor(tonumber(currentTime[2]) / 1000)
local cutoff = nowMs - windowMs

-- Window is defined as (now-W, now].
redis.call("ZREMRANGEBYSCORE", key, "-inf", cutoff)

local count = redis.call("ZCARD", key)
if count >= limit then
  local earliest = redis.call("ZRANGE", key, 0, 0, "WITHSCORES")
  local firstMs = tonumber(earliest[2])
  local retryMs = math.max(1, firstMs + windowMs - nowMs)
  return {0, 0, retryMs}
end

local added = redis.call("ZADD", key, "NX", nowMs, attemptId)
if added ~= 1 then
  -- Do not double-count an attempt ID that already exists.
  -- The application should handle the prior call's result per its protocol.
  return {-1, limit - count, 0}
end

-- Keep the key until after the newest request exits the window.
redis.call("PEXPIRE", key, windowMs + 1000)
return {1, limit - count - 1, 0}
~~~

Example invocation via `redis-cli` to verify syntax and output in a test environment (replace the script placeholder with the code above or use `EVALSHA` managed by the Java client):

~~~text
EVAL "<Lua sliding window script>" 1 rl:sw:v1:user-42:search 5 10000 attempt-001
-- -> {1, 4, 0}: request accepted, 4 slots remaining in window
~~~

This is **illustrative syntax**—`<Lua sliding window script>` must be replaced with actual Lua code; never run the literal placeholder string in production.

**Reading the output:** `allowed=1` permits processing; `0` returns `429` with `retryAfterMs`; `-1` indicates a duplicate attempt ID, which should resolve via stored idempotency state or raise an internal error. Never treat `-1` as a fresh allowed request.

**Limitations and assumptions:**

- Java must generate distinct attempt IDs per invocation. Never use `nowMs` alone as the member: multiple requests in the same millisecond will overwrite the member and corrupt the count.
- If the client times out after the script runs and retries with a **new** attempt ID, the quota may be deducted **twice**. When you need exactly one logical operation counted, use an idempotency key and store outcomes separately; rate limiting does not replace idempotency.
- Assumes the Redis clock progresses fairly smoothly; if the node's clock jumps or failover moves to a node with a different clock, the window can skew. NTP sync, time-skew testing, and monitoring are essential.
- Redis returns atomic results on **the primary owning the key**, but newly written markers may not replicate before failover; do not rely solely on this script as absolute quota proof across every failure.
- Never allow clients to supply arbitrary `limit`/`windowMs` from HTTP. Those values must come from trusted server policy; if configuration changes, define a state transition or include a policy version in keys.

### 4.4. Memory, Processing Time, and Approximate Variants

With a sliding-window log, each accepted request occupies one member in the ZSET. If `N = 100` and `W = 60 seconds`, one principal key can hold up to ~100 active members. With 1 million independent users, total keys, members, and Redis overhead can become large.

Typical complexity:

| Operation | Estimated Complexity |
|---|---|
| `ZADD` | `O(log N)` |
| `ZCARD` | `O(1)` |
| `ZREMRANGEBYSCORE` | `O(log N + M)` where `M` is elements removed |
| Memory | `O(N)` per limit key if recording only accepted requests |

To save memory, you can use an **approximate sliding-window counter**, storing counts in two consecutive buckets and interpolating by remaining time:

\[
\widehat{c} = c_{\text{current}}
  + c_{\text{previous}}\left(1-\frac{\text{elapsed}}{W}\right)
\]

This algorithm only **estimates** requests within the window and can over- or under-admit compared to exact limits when traffic clusters near boundaries. Do not choose an approximate variant if you need a hard guarantee of "no more than N times in any window W."

## 5. Token Bucket: Controlled Bursts and Sustained Rate

### 5.1. Model

A bucket has:

- **Capacity `B`:** maximum tokens when the bucket is full.
- **Refill rate `r`:** token replenishment speed, in *tokens/second*.
- **Cost `c`:** tokens consumed by one request.
- **Balance `b`:** remaining tokens.
- **Last refill time:** timestamp used to compute tokens added since the previous evaluation.

At time `t`, after `Δt` seconds:

\[
b_{\text{refilled}}=\min(B,\; b_{\text{previous}} + r\Delta t)
\]

Decision:

\[
\text{allow} \iff b_{\text{refilled}}\ge c
\]

If allowed, remaining tokens become `b_{\text{new}} = b_{\text{refilled}} - c`. If denied, keep the refilled balance (without subtracting `c`) and calculate the minimum wait until enough tokens accumulate:

\[
\text{retryAfterSeconds}
  =\frac{c-b_{\text{refilled}}}{r}
\quad \text{when } b_{\text{refilled}} < c
\]

Example with `B = 5 tokens`, `r = 1 token/second`, each request costing `c = 1`:

~~~text
0s:  bucket full at 5 tokens, accepts 5 requests -> 0 left
0s:  6th request -> rejected, earliest retry after 1 second
1s:  1 token refilled -> accepts 1 request
3s:  if no requests between 1s and 3s, 2 tokens available -> accepts up to 2 requests
8s:  if idle continues, bucket refills back up to capacity 5
~~~

Key takeaway: maximum burst is `B`. After an initial burst, the long-term sustained rate is roughly `r` tokens/second. If requests carry different costs, request throughput scales accordingly with cost.

### 5.2. How Token Bucket Differs from Sliding Window

For the same 1 request/second average target:

- **Sliding window `N = 60, W = 60s`:** can immediately accept 60 requests if the prior window was empty, then accepts none until the earliest requests exit the window.
- **Token bucket `B = 10, r = 1/s`:** only accepts 10 requests immediately if the bucket is full, then admits roughly 1 more request per second.

Both setups have similar long-term average rates, yet **very different burst shapes**. Sliding windows express "no more than N requests in W"; token buckets express "accumulate up to B units of work and consume at refill rate r."

Token buckets typically suit smoothing downstream load and protecting endpoints with variable costs. Sliding windows suit rolling-window quota rules like "no more than five OTP requests in ten minutes."

## 6. Token Bucket with Redis Hash and Lua

### 6.1. State Representation

Use one `Hash` per principal/scope:

~~~text
Key: rl:tb:v1:tenant-17:user-42:search

tokens   = 7.5
last_ms  = 1793500000000
TTL      = idle time sufficient for the bucket to refill to full
~~~

No cron job is needed to refill tokens. Perform **lazy refill**: when a request arrives, compute tokens accrued over elapsed time and update the balance and timestamp. If nobody uses the bucket, the key can expire; the next access initializes a full bucket.

**Important condition:** the Hash's idle TTL must be **no shorter than the full-refill time** `B/r` (converted to milliseconds). If Redis deletes the key before the bucket should have refilled, the next request gets a full bucket earlier than policy permits.

### 6.2. Single-Key Lua Token Bucket

The following example uses Lua floating-point numbers for tokens. It suits learning the algorithm and general rate limits; applications requiring high-precision accounting should use **fixed-point integer units** (e.g., microtokens) to limit floating-point rounding error.

~~~lua
-- KEYS[1]: bucket state Hash
-- ARGV[1]: capacity B (tokens)
-- ARGV[2]: refillPerSecond r (>0, tokens/sec)
-- ARGV[3]: cost c (>0 and <= B)
-- ARGV[4]: idleTtlMs (>= B/r * 1000)
-- Output: {allowed, remainingWholeTokens, retryAfterMs}

local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttlMs = tonumber(ARGV[4])

if not capacity or capacity <= 0
   or not refill or refill <= 0
   or not cost or cost <= 0 or cost > capacity
   or not ttlMs or ttlMs < math.ceil(capacity * 1000 / refill) then
  return redis.error_reply("INVALID_BUCKET_ARGUMENTS")
end

local currentTime = redis.call("TIME")
local nowMs = tonumber(currentTime[1]) * 1000
  + math.floor(tonumber(currentTime[2]) / 1000)

local existing = redis.call("HMGET", key, "tokens", "last_ms")
local tokens
local lastMs

if not existing[1] and not existing[2] then
  -- New bucket starts full.
  tokens = capacity
  lastMs = nowMs
elseif not existing[1] or not existing[2] then
  return redis.error_reply("CORRUPT_BUCKET_STATE")
else
  tokens = tonumber(existing[1])
  lastMs = tonumber(existing[2])
  if not tokens or not lastMs then
    return redis.error_reply("CORRUPT_BUCKET_STATE")
  end
end

-- Clamp negative delta if the clock steps backward.
local elapsedMs = math.max(0, nowMs - lastMs)
tokens = math.min(capacity, tokens + elapsedMs * refill / 1000)
lastMs = math.max(nowMs, lastMs)

local allowed = 0
local retryMs = 0
if tokens >= cost then
  allowed = 1
  tokens = tokens - cost
else
  retryMs = math.ceil((cost - tokens) * 1000 / refill)
end

redis.call("HSET", key,
  "tokens", string.format("%.9f", tokens),
  "last_ms", lastMs)
redis.call("PEXPIRE", key, ttlMs)

return {allowed, math.floor(tokens), retryMs}
~~~

With `capacity=10`, `refill=2 tokens/sec`, `cost=1`, `idleTtlMs=60000`, the bucket allows an immediate burst of 10 requests. Once empty, the 11th request must wait at least around 500 ms if no other request consumes tokens first.

**Notes on semantics:**

- `retryAfterMs` is only an **earliest estimate** of when enough tokens will be available if no other request consumes them first; it is not a reservation guaranteeing the next request will succeed.
- `remainingWholeTokens` uses `floor` to return a whole integer for display; the bucket might hold 0.7 tokens, insufficient for a cost=1 request. If smaller units need display, define explicit rounding rules.
- `HSET` and `PEXPIRE` run together in Lua, so deciding, refilling, and persisting state cannot be interleaved by other requests on the same Redis node.
- On the rejected path, the script still updates `last_ms` and the refilled balance. TTL refreshes with key activity, which is why the idle TTL policy must be sufficiently long.
- Lua floats and `%.9f` formatting have finite precision. For tiny costs or strict financial constraints, switch to fixed-point integers with overflow checks; do not use the sample script as a financial ledger.
- Changing rate/capacity config while a Hash is live can alter the meaning of stored tokens; include a version in keys or plan a state transition when updating policies.

### 6.3. Weighted Tokens: Heavy Requests Spend More Budget

A standard read endpoint might cost 1 token, generating a large report 5 tokens, and bulk data export 10 tokens. In a token bucket, pass the corresponding `cost` to Lua based on **server-side evaluation**. Never let clients submit a lower cost to bypass limits.

If `cost > B`, the request can **never have enough tokens**. The script above rejects the arguments as a configuration error. Ensure capacity is at least as large as the highest supported endpoint cost, or break work down in a controlled way.

## 7. Comparing the Two Algorithms and Choosing One

| Criterion | Sliding-Window Log (`ZSET`) | Token Bucket (`Hash`) |
|---|---|---|
| Policy most naturally expressed | "At most N requests in any W seconds" | "Up to B token burst, refilling r tokens/sec" |
| Burst behavior | Can accept up to N requests right away when window is empty | Burst capped at B and current token level |
| Long-term sustained rate | Roughly N/W requests/sec under continuous load | Roughly r/c requests/sec if each request costs c |
| Redis state per key | Up to ~N sorted-set members | Two fields: `tokens` and `last_ms` |
| Complexity | `O(log N + M)` for pruning old + inserting | `O(1)` in commands/fields |
| Accuracy | Exact within one key/primary with intact data and valid clock | Computed from refill; subject to floating-point error if using floats |
| Concurrent requests | Lua serializes execution, no over-admission on same primary | Lua serializes execution, never overspends tokens on same primary |
| When Redis state is lost | Window becomes empty early, admitting more requests | Bucket initializes full early, allowing a fresh burst |
| Best scenarios | OTP, policies limiting X actions per W | High-throughput API throttling, downstream protection, weighted requests |

**Neither algorithm guarantees global quotas across multiple Redis primaries or independent regions** without cross-coordination. Define "global" according to routing topology and where keys reside.

### 7.1. Should Multiple Limits Be Combined?

Sometimes you need:

- `10 requests/second/user` to control bursts.
- `500 requests/minute/tenant` for resource allocation.
- `5 OTP sends/10 minutes/account` to curb abuse.

You can chain limiters sequentially at the API gateway and application. However, checking the user key first and the tenant key second on two different slots means a request rejected at step two may **have already deducted** quota from step one. If the system requires all-or-nothing acceptance/deduction across multiple quotas, design atomicity explicitly: keys in the same Redis Cluster slot can share one multi-key Lua script, or use another coordination/partitioning scheme; never assume separate Redis calls form a global transaction.

At each layer, specify whether it "counts requests **accepted at this layer**" or "counts **all attempts**." These serve different goals: anti-abuse limits often count failed attempts too, while processing-cost limits should deduct only when work is genuinely admitted.

## 8. Integrating into Java/Spring with a Redis Client

### 8.1. Calling Lua via Spring Data Redis

Spring Data Redis provides `RedisScript` to execute Lua, while clients like Lettuce/Jedis handle `EVAL`/`EVALSHA`. You can declare a `RedisScript<List>` bean from tested Lua text and invoke it via `StringRedisTemplate`.

The Java example below shows **illustrative method snippets**: `slidingWindowScript` contains the script from section 4; `tokenBucketScript` contains the script from section 6. Full integration requires bean wiring, Spring Data Redis version selection, and connection error handling.

~~~java
record RateLimitDecision(boolean allowed, long remaining, long retryAfterMs) {}

RateLimitDecision slidingWindow(
        String principalKey, int limit, Duration window) {
    String attemptId = UUID.randomUUID().toString();

    List<?> raw = redisTemplate.execute(
        slidingWindowScript,
        List.of(principalKey),
        String.valueOf(limit),
        String.valueOf(window.toMillis()),
        attemptId
    );

    if (raw == null || raw.size() != 3) {
        throw new IllegalStateException("Missing rate-limit result");
    }
    long code = ((Number) raw.get(0)).longValue();
    long remaining = ((Number) raw.get(1)).longValue();
    long retryMs = ((Number) raw.get(2)).longValue();

    if (code == -1) {
        throw new IllegalStateException("Duplicate evaluation attempt ID");
    }
    return new RateLimitDecision(code == 1, remaining, retryMs);
}

RateLimitDecision tokenBucket(
        String principalKey,
        int capacity,
        double refillPerSecond,
        int cost,
        Duration idleTtl) {
    List<?> raw = redisTemplate.execute(
        tokenBucketScript,
        List.of(principalKey),
        String.valueOf(capacity),
        String.valueOf(refillPerSecond),
        String.valueOf(cost),
        String.valueOf(idleTtl.toMillis())
    );

    if (raw == null || raw.size() != 3) {
        throw new IllegalStateException("Missing token-bucket result");
    }
    return new RateLimitDecision(
        ((Number) raw.get(0)).longValue() == 1,
        ((Number) raw.get(1)).longValue(),
        ((Number) raw.get(2)).longValue()
    );
}
~~~

Ensure `RedisTemplate` uses appropriate serializers for keys and arguments, `RedisScript` declares `List.class` as its result type, and callers handle the numeric types returned by the client. In this pseudocode, `redisTemplate` is an injected `StringRedisTemplate`; imports, classes, and bean definitions are omitted to keep focus on the algorithms.

In Redis Cluster, single-key scripts route to the node owning the hash slot; **do not sneak in another key from a different slot** inside a script. Configure timeouts, connection pools, and topology refresh in the Java client to match traffic load and failover behavior.

### 8.2. Where to Place the Limiter in the HTTP Pipeline?

~~~mermaid
flowchart TD
    R["HTTP request"] --> P["Resolve trusted IP / authenticate user"]
    P --> Q["Select policy by principal, tenant, and endpoint"]
    Q --> L["Lua rate limit on Redis"]
    L --> A{"Accepted?"}
    A -- "No" --> X["HTTP 429 + Retry-After"]
    A -- "Yes" --> S["Business validation, idempotency if needed, handle request"]
    S --> B["HTTP response + metrics"]
    L --> E{"Redis error?"}
    E -- "Yes" --> F["Bounded fail-open or fail-closed per policy"]
~~~

For unauthenticated login endpoints, place a pre-login limiter based on trusted IP or other anti-abuse signals, and optionally add a per-principal limiter once the account is identified. For authenticated endpoints, take principal/tenant from the server's security context, never trusting a caller-supplied `userId`.

If a request carries an `Idempotency-Key` and is merely a retry after a timeout, specify how the limiter handles it: count **attempts** to prevent abuse, or look up the prior completed outcome first so business cost is not charged again. You can separate the network/attempt limiting layer from the new-work limiting layer. **Never use a token bucket as the sole mechanism guaranteeing idempotency.**

### 8.3. Returning HTTP 429 and Retry-After

An illustrative response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{"code":"RATE_LIMITED","retryAfterMs":2500}
~~~

`Retry-After` in integer seconds should be `ceil(retryAfterMs / 1000)`; in the example, 2,500 ms rounds up to 3 seconds. This value is only an estimate of when retrying may succeed; a request can still be rejected if quota continues to be consumed.

Depending on the API contract, you may add headers reporting limit, remaining, and reset time. Never expose principal keys, internal Redis keys, other tenants' info, or unnecessary infrastructure details. Status `429` should be kept distinct from `503` caused by Redis unavailability or downstream overload so clients apply the right backoff.

### 8.4. When Redis Is Unresponsive

Do not default every endpoint to the same strategy:

| Case | Handling Approach |
|---|---|
| Low-risk public read APIs | Can fail-open **bounded by local fallback**, concurrency limits, and monitoring to avoid downstream overload |
| Sending OTPs, login attempts, sensitive actions | Can fail-closed or switch to a backup limiter with suitable guarantees; avoid opening floodgates when Redis is down |
| Transactional APIs with idempotency | Preserve transactional invariants in a durable store; decide rate-limit failure behavior per contract without bypassing deduplication |
| Redis Cluster failing over | Retry scripts boundedly with timeout/jitter; emit metrics and recognize the prior call's outcome may be unknown |

A local fallback in each Java instance **is no longer a cluster-wide limit**. With 10 instances each allowing 10 requests, the total can reach 100 requests in the same interval. Explicitly document degraded mode and its temporary limits.

## 9. Consistency, Replication, Persistence, and Redis Cluster

### 9.1. Atomicity on One Primary Does Not Equal Absolute Durability

Lua scripts ensure no two requests interleave modifications on the same key on a Redis primary. However:

1. Redis primary executes the script and returns "allowed."
2. Primary crashes before the state write is replicated or persisted durably.
3. The promoted replica holds older quota state.
4. New requests may be admitted beyond the total already granted earlier.

Redis replication defaults to **asynchronous**; AOF/RDB and `WAIT` play durability or synchronization roles but do not turn every admission into a globally durable transaction. If a quota policy is a strict safety invariant across failovers/regions, design coordination with stronger guarantees and accept the latency/availability trade-offs.

### 9.2. Reading/Writing on the Primary Owning the Slot

Both Lua scripts above mutate state, so they must run on the **primary** owning the key. Never offload quota checks to read replicas just to save load: replication lag can yield wrong decisions. In Redis Cluster:

- Use a client supporting slot routing, `MOVED`, and `ASK`.
- Keeping each limiter in **one key** lets scripts run cleanly on one slot.
- Shard keys by principal/tenant/scope to distribute load; a single global key easily becomes a **hot key** and does not scale with shard count.
- Global limits across multiple regions require a shared coordinator or cross-region quota allocation; independent per-region clusters multiply total capacity by the number of active regions.

### 9.3. Eviction and TTL Directly Impact Quotas

When Redis removes a limiter key early due to `maxmemory-policy` or errors:

- Sliding window behaves as if there were no prior requests.
- Token bucket initializes completely full.

Both cases can **admit more traffic than intended**. Monitor `evicted_keys`, memory, `maxmemory-policy`, active keys, and TTL health. For sensitive limits, consider dedicated Redis deployments and non-evicting policies (paired with memory limits and backpressure).

For token buckets, `PEXPIRE` with idle TTL deletes the key only after enough time for the bucket to refill. If eviction occurs **before** full refill, state resets prematurely. For sliding windows, TTL based on the **most recent accepted request** preserves the list for as long as needed; rejected requests need not keep the key alive forever.

### 9.4. Time Management

Using Redis server `TIME` reduces clock skew across Java instances, yet does not guarantee the server clock never steps backward or jumps forward. Production deployments need:

- Synchronized clocks on Redis nodes, plus drift/clock-adjustment monitoring.
- Clear boundary definitions: in sliding window `(t-W, t]`, an event at exactly `t-W` has exited the window.
- Testing time skew during failovers or restores.
- 64-bit millisecond timestamps in Java; never cast into `int`.
- Never trusting timestamps supplied by untrusted clients for quota decisions.

## 10. Performance and Scalability

### 10.1. Every Request Adds One Redis Round Trip

A rate limiter sitting in front of business logic can affect latency for **every** request. Lua merges multiple steps into one round trip; however, Lua still consumes execution time on Redis, and overly long scripts can raise latency for other commands.

Measure:

- p50/p95/p99 latency of Redis `EVALSHA`, including network time.
- Script QPS by algorithm, scope, and accept/reject ratio.
- CPU, memory, network, and latency spikes on Redis primaries.
- ZSET sizes on hot keys, items pruned per call, and very large windows.
- Active principals/scopes and key/TTL overhead; key count often matters as much as request rate.

If millions of decisions/sec are required, evaluate gateway-level limiting, local limits with pre-allocated quotas, smart sharding, or specialized systems. These approaches trade off strict global precision; document the permitted deviation clearly.

### 10.2. Choosing Parameters to Avoid Overloading Redis

For sliding windows:

- Do not set huge `N` per user without enough RAM to hold the ZSETs.
- Choose `W` to fit business needs; multi-day windows logging every individual request are memory-heavy.
- If approximate quotas suffice, consider bucketed sliding-window counters instead of per-event logs.

For token buckets:

- Capacity `B` bounds the maximum burst hitting the backend.
- Refill `r` must not exceed the sustained rate downstream can handle **across shared callers**.
- Cost `c` reflects resource pressure; use integers or fixed point when precision matters.
- Idle TTL ≥ full refill duration; track key cardinality and policy changes.

Never turn Redis keys into an "unbounded historical log"; Redis excels at holding TTL-bound rate-limit state, while long-term auditing belongs in a suitable store.

## 11. Metrics, Alerting, and Operational Policies

| Suggested Metric Name | Description | Signals to Investigate |
|---|---|---|
| `rate_limit_decisions_total{algorithm,outcome,scope}` | Accept/reject/error ratio | Sudden reject spikes after deploy or scope imbalance |
| `rate_limit_duration_seconds` | Duration of a quota check | Rising p95/p99, Redis nearing capacity limits |
| `rate_limit_retry_after_seconds` | Suggested wait time on rejection | Spikes may indicate abuse traffic or misconfigured thresholds |
| `rate_limit_policy_version` | Active policy version | Multiple instances running mismatched configs |
| `rate_limit_backend_errors_total` | Redis errors, timeouts, exceeded MOVED/ASK retries | Risk of wrong limits or entering fallback |
| `rate_limit_fallback_total{mode}` | Fail-open/fail-closed/local fallback count | Redis failing while API runs in degraded mode |
| `rate_limit_active_keys` | Active principals/scopes estimated from monitoring | Rapid cardinality growth, RAM exhaustion risk |
| `redis_evicted_keys`, `redis_used_memory_bytes` | Redis memory state | Eviction resetting limiter history |
| `rate_limit_hot_key_alerts` | Keys with very high evaluation frequency | One principal/global scope bottlenecking a shard |

Metric labels should use bounded sets like `algorithm`, `scope`, and `outcome`; never put user IDs, IPs, raw API keys, or high-cardinality tenant IDs into labels, as that causes label explosion and potential data leaks.

Alerts must distinguish **high legitimate traffic** from **attacks/abuse**. High `429` rates may mean the limiter is doing its job; more concerning events are Redis errors, prolonged fail-open, downstream overload despite rate limiting, or quota drift after failover.

## 12. Practical Design Scenario: Search and OTP APIs

Suppose a Java platform has:

- `GET /api/search` calling a search service with high traffic that can tolerate small bursts.
- `POST /api/otp/send` calling a paid SMS service, allowing no more than 5 accepted sends in **any 10 minutes** per account.
- Multiple Spring Boot instances sharing a Redis Cluster.

### 12.1. Choosing Algorithms

| API | Algorithm | Illustrative Policy | Redis Key |
|---|---|---|---|
| Search | Token bucket | B = 10, r = 2 tokens/sec, cost = 1 | `rl:tb:v1:tenant:user:search` |
| OTP send | Sliding-window log | N = 5, W = 600,000 ms | `rl:sw:v1:tenant:account:otp` |

Both policies are technical examples and must be tuned to real requirements. For OTP, add gateway/IP protections, device checks, or anomaly detection; per-account rate limiting alone can be abused to lock out legitimate users. Also clarify whether **an accepted request** equals **an SMS sent**. If the SMS provider fails after the limiter records the attempt, decide whether to refund quota—and if refunding, prevent repeat refunds and abuse.

### 12.2. Token Bucket Timeline

Assume the search bucket starts full at `B=10`, refill `r=2/s`, each request costing 1 token:

| Timestamp | Event | Tokens Before Decision | Outcome | Remaining Tokens |
|---|---|---:|---|---:|
| 12:00:00.000 | 10 concurrent requests, serialized by Lua | 10 down to 1 | All 10 accepted | 0 |
| 12:00:00.000 | 11th request | 0 | Rejected; wait at least ~500 ms | 0 |
| 12:00:01.000 | 1 request | 2 | Accepted | 1 |
| 12:00:01.100 | 2 closely spaced requests | 1.2 tokens; first uses 1 | First accepted; second rejected with 0.2 left | 0.2 |
| 12:00:06.000 | No requests from 12:00:01.100 until now | Refilled near full (capped at B=10) | Can accept a new burst per actual balance | Depends on requests |

Between 12:00:01.000 and 12:00:01.100, the bucket refills 0.2 tokens: from 1 to 1.2, leaving 0.2 after the first request. The timeline assumes decisions occur in exact chronological order without intervening requests.

### 12.3. Sliding Window Timeline for OTP

Five OTP requests are accepted at:

~~~text
09:00:00
09:00:02
09:00:10
09:02:00
09:09:59
~~~

A sixth request at `09:09:59.500` is rejected: all five marks remain in the 10-minute window. At `09:10:00.000`, `09:00:00` has just exited `(09:00, 09:10]`, so one request can be accepted.

This is the contrast with fixed windows: the system does not reset all five slots simply because the clock ticked into minute 09:10.

## 13. Testing Concurrency, Boundaries, and Failures

| Test Case | Input/Scenario | Expected Outcome |
|---|---|---|
| SW: below limit | 4 requests, N=5/W=10s | All 4 accepted; remaining decreases |
| SW: at limit | 5 requests in the same window | Exactly 5 accepted, 6th rejected |
| SW: exact boundary | One request at t=0, new request at t=W | Request at t=0 is pruned before counting |
| SW: concurrent requests | 100 Java threads/instances, N=10 | No more than 10 allowed decisions on a healthy primary |
| SW: same-millisecond requests | Distinct attempt IDs, identical timestamps | Each request occupies one member, no overwrites |
| SW: duplicate attempt ID | Repeat call with same marker | Script returns duplicate code instead of silently granting another slot |
| TB: full bucket | B=5, r=1/s, send 6 instant requests | 5 accepted, 1 rejected, retry ~1s |
| TB: partial refill | B=5, after 500ms 0.5 tokens remain | Cost=1 insufficient; retry ~500ms |
| TB: long idle | No requests for ≥ B/r | Bucket caps at B, never grows unbounded |
| TB: weighted cost | B=10, request cost=6 | 4 left after accept; next cost=6 request rejected |
| Multi-JVM contention | Same principal, multiple app replicas | Lua serializes decisions, total allowed matches policy |
| Redis eviction or key loss | Delete rate-limit state while active | Tests expose reset risk and verify fallback/policy execution |
| Redis failover right after allow | Primary dies before replica gets write | Assess potential marker loss, quota drift, and alerts |
| Redis timeout | Script may have executed even if Java missed response | Handle unknown outcome; retries do not blindly share meaning |
| Policy change while key live | N, W or B, r changes | State transitions by version or defined rules |
| 2 regions with separate clusters | Principal sends concurrently in both regions | Observe total allowed can exceed global target without coordination |
| Node clock adjusted | TIME jumps forward/backward | Drift captured, elapsed stays non-negative, alerts fire |

For load tests, record **actual accepted requests**, **successful Redis commands**, **latency**, **retry count**, **rejection rate**, and **downstream load**. An accurate allowed counter whose Redis latency spikes too high can still cause the overall system to miss its SLO.

### 13.1. Inspecting Redis State in a Test Environment

~~~bash
# Sliding-window log for a principal; check remaining members.
redis-cli -h redis.internal -p 6379 ZCARD rl:sw:v1:tenant-17:user-42:search
redis-cli -h redis.internal -p 6379 ZRANGE rl:sw:v1:tenant-17:user-42:search 0 -1 WITHSCORES

# Token bucket: two fields for balance and timestamp.
redis-cli -h redis.internal -p 6379 HGETALL rl:tb:v1:tenant-17:user-42:checkout

# Both keys should have policy-compliant TTLs.
redis-cli -h redis.internal -p 6379 PTTL rl:sw:v1:tenant-17:user-42:search
redis-cli -h redis.internal -p 6379 PTTL rl:tb:v1:tenant-17:user-42:checkout

# Inspect memory and eviction status.
redis-cli -h redis.internal -p 6379 INFO memory
redis-cli -h redis.internal -p 6379 INFO stats
~~~

`PTTL = -2` means the key does not exist; `-1` means the key has no expiration. For TTL-backed limiters, `-1` may indicate code writing state without `PEXPIRE`. These commands inspect state at one instant; they do not replace end-to-end tests across multiple Java instances.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Separate non-atomic `GET`/`INCR`/`EXPIRE` or `ZCARD`/`ZADD` | Concurrent requests get admitted past limit | Single-key Lua or equivalent atomic mechanism |
| Using fixed window while thinking it is sliding window | Huge bursts right across boundaries | Use ZSET log or sliding counter with documented error bounds |
| ZSET member is only the timestamp | Same-millisecond requests overwrite each other | Use a unique attempt ID |
| Omitting TTL / setting TTL too short | RAM leaks or premature quota resets | Set TTL from W or full-bucket refill duration |
| Putting all limiters on one global Redis key | Hot key bottleneck on a single shard | Pick proper scope and partitioning; evaluate global limits separately |
| Trusting rate-limit data from read replicas | Replication lag, stale state | Execute atomic decisions on the primary |
| Assuming failover never drops quota | Primary can lose unreplicated writes | Define acceptable drift and fallback behavior |
| Letting clients pass arbitrary limit, cost, or tenant | Policy bypass | Authenticate scope; load parameters from server policy |
| Unbounded fail-open when Redis errors | Downstream overload or broken abuse protection | Bounded fail-open or fail-closed based on sensitivity |
| Very large token bucket capacity with tiny refill | Bursts overwhelm backend | Pick B to match actual burst capacity downstream can handle |
| Treating Lua `allowed` as proof business work succeeded | Retries can cause duplicate side effects | Keep idempotency/transactions independent from rate limiting |
| Labeling metrics with user IDs or API keys | Metric cardinality explosion and data leaks | Use bounded labels like policy/scope/outcome |

## 15. Practice Exercise

A Java service runs 8 replicas using Redis Cluster. `GET /search` must average no more than 3 requests/second/user while permitting a burst of 9 requests. `POST /otp/send` must accept no more than 4 requests in **any 5 minutes**. Redis may experience failovers, and the application must return `429` with retry timing.

**Requirements:**

1. Choose an algorithm for each endpoint, specifying `B`, `r` or `N`, `W` and the corresponding Redis data type.
2. With a full search bucket at t=0, send 12 instant requests. How many are accepted? With no further requests, how long until the next request can be accepted?
3. For OTP, four requests are accepted at `08:00:00`, `08:00:01`, `08:02:00`, `08:04:59`. Is a request at `08:04:59.500` accepted? What is the earliest time another request can be accepted?
4. Two API instances both see one slot left in the window. Why are separate `ZCARD` then `ZADD` commands unsafe? How does Lua handle this?
5. If a token-bucket key is evicted by Redis right after spending all tokens, what happens? How should operations and fallback be configured for sensitive endpoints?
6. Suppose the business adds a 200 requests/minute tenant-wide limit. If user quota and tenant quota live on two different Redis Cluster slots, can one script atomically deduct both? Propose a solution and state its trade-offs.

**Suggested answers:**

- Search uses token bucket `B=9`, `r=3 tokens/sec`, `cost=1`; the first 9 requests are accepted and 3 rejected; once empty, the next request has enough for one token after roughly `1/3 second`.
- OTP uses sliding-window log, `N=4`, `W=300,000ms`; the `08:04:59.500` request is rejected, and the earliest time for another slot is `08:05:00` when the `08:00:00` entry exits the window.
- Lua atomically checks and writes state on one primary; separate reads and writes have race conditions.
- Eviction erases history or recreates a full bucket; configure appropriate memory/persistence policies, alerts, and deliberate risk-based fallbacks.
- Two keys on different slots cannot be combined in one atomic multi-key Redis Cluster Lua script; you can co-locate them in one slot if load concentration is acceptable, use a dedicated coordinator, or accept approximate tiered checks.

## 16. Key Takeaways

- **Sliding windows** limit requests across every continuous `W` span; an exact log can be stored using a Redis `Sorted Set` and Lua at the cost of per-request memory.
- **Token buckets** allow bursts up to `B` and refill at rate `r`; use a Redis `Hash` with token count and timestamp, updated atomically via Lua.
- **One key on one primary** prevents races across multiple Java instances. That alone does not prevent losing quota state during Redis failover, eviction, or across separate regions.
- **Rate limiting and idempotency solve different problems**: one throttles resource frequency, while the other protects business effects under retries.
- Policies must clearly define principal, scope, cost, TTL, retry semantics, fallback paths, and observability—verified through concurrency, boundary, latency, failover, and realistic load tests.
