# Atomicity, TTL, and Contention Handling in Redis Rate Limiters

## 1. The Problem: One Quota, Many Concurrent Requests

Suppose an API allows each user to send at most **100 requests in 60 seconds**. The system runs eight Java instances behind a load balancer. When a user sends 1,000 requests simultaneously, all eight instances must agree on which requests are allowed. An in-memory JVM counter is insufficient because each instance only sees part of the traffic.

Redis is commonly used to store rate-limiter state because operations on Strings, Hashes, and Sorted Sets have low latency and single commands execute atomically on the node owning the key. However, combining multiple commands, misusing TTLs, choosing the wrong window model, or assuming replicas have caught up can lead to **over-admission, false blocks, immortal keys, or double-counting on retries**.

A reliable rate limiter must answer four questions simultaneously:

1. **Correct under contention:** can 1,000 concurrent requests exceed the limit of 100?
2. **Correct in time:** when does a window start/end, and does TTL expire counters at the right time?
3. **Correct in semantics:** is a request retried after a timeout counted twice; do rejected requests consume quota?
4. **Correct under failure:** if Redis is overloaded, promotes a new primary, or disconnects, does the API allow, reject, or switch to a fallback limit?

This lesson belongs to the **Application Patterns** chapter in the **DATABASE_ENGINE_KEY_VALUE_REDIS** module. Techniques apply directly to Java clients, Redis Strings/Hashes/Sorted Sets, TTL, scripting, replication, Sentinel, and Redis Cluster. Redis Streams can serve eventing, telemetry, or asynchronous quota issuance in specialized architectures, but do not by themselves replace atomic checks and grants on the request path.

After this lesson, you will be able to design, implement, explain, and test a distributed rate limiter with clear requirements for throughput, fairness, data protection, availability, and accuracy.

## 2. First, Precisely Define "100 Requests in 60 Seconds"

That phrase can mean several different things:

| Model | What Does "100 Requests in 60 Seconds" Mean? | Characteristics |
|---|---|---|
| Clock-aligned fixed window | Each interval 12:00:00–12:00:59, 12:01:00–12:01:59 allows at most 100 | Simple, but susceptible to boundary bursts |
| First-request fixed window | A 60-second window starts when the key is absent and the first request arrives | Easy with INCR/EXPIRE, but misaligned with wall-clock windows |
| Sliding window log | In **any** continuous 60-second span, at most 100 events are accepted | Exact per stored event; higher memory cost |
| Sliding window counter | Estimates a sliding window from weighted adjacent buckets | Lighter than a log, but approximate |
| Token bucket | Up to C tokens; tokens refill at rate r, each request consumes tokens | Allows controlled bursts |
| Leaky bucket / pacing | Requests drain at a steady rate or queue up | Smooths load; can increase latency and build backlog |

For a fixed window capped at 5/minute: a client can send 5 requests at **12:00:59.900** and 5 at **12:01:00.100**. That puts 10 requests within 200 ms while each clock minute stays valid. If the system cannot tolerate this burst, choose a sliding window or a token bucket with a fitting burst capacity.

**A rate limiter is first and foremost a business contract**, and only secondarily a set of Redis commands. You must also agree on: counting by user, IP, API key, tenant, or route; counting incoming requests vs. successful business outcomes; whether retries count again; UTC vs. another clock; and fail-open vs. fail-closed on Redis errors.

## 3. Why One Atomic Redis Operation Is Not Enough for the Whole Flow

### 3.1. Race Condition with GET Then SET

Suppose a key currently holds 99 and the limit is 100. Two requests A and B run concurrently:

~~~text
A: GET rl:user42 -> 99
B: GET rl:user42 -> 99
A: Since 99 < 100, SET 100; allow
B: Since 99 < 100, SET 100; allow
Result: both are allowed, Redis only records 100
~~~

This bug is a **lost update**. Each `GET` or `SET` is individually atomic, but the `GET–SET` pair does not form an atomic read–check–write operation.

### 3.2. Atomic INCR Still Has a TTL Failure Window

A common fix attempt:

~~~redis
INCR rl:user42
EXPIRE rl:user42 60
~~~

`INCR` is atomic, so two requests never receive the same incremented value. Still, two commands are two independent operations. If Redis processes `INCR` and the Java client crashes before `EXPIRE`, the key can become **a key with no TTL**. Calling `EXPIRE 60` on every request continuously pushes out expiration; a steady sender might never see the window reset.

Another error-prone variant:

~~~text
count = INCR key
if count == 1:
    EXPIRE key 60
~~~

This only sets TTL on the first increment, yet **the failure gap remains** between `INCR` and `EXPIRE`. Putting `EXPIRE` inside `if count == 1` provides zero crash safety between the two calls.

### 3.3. Checking Quota and Granting Quota Must Share One Decision Point

Never do this:

~~~text
count = GET key
if count < limit:
    INCR key
    allow()
~~~

Even though `INCR` itself is atomic, multiple requests can read below the limit before any increments happen, overshooting the quota. The right approach is executing **condition and update** inside a single atomic unit such as a Lua script or Redis Function on the owning primary/shard.

~~~mermaid
flowchart LR
    A[Request A] --> P[Redis Primary]
    B[Request B] --> P
    C[Request C] --> P
    P --> S[Lua: read state, check quota, update and set TTL]
    S --> O[Return single decision per request]
~~~

### 3.4. Scope of Redis Atomicity

- A single command such as `INCR`, `HINCRBY`, `ZADD`, or `HSET` runs atomically on the node executing it.
- A Lua script / Redis Function can inspect and mutate multiple keys on the same node without another client's commands interleaving while it runs.
- `MULTI/EXEC` runs queued commands sequentially and `WATCH` supports optimistic transactions, but **MULTI/EXEC does not automatically roll back prior succeeded commands if a later command errors at runtime**.
- In Redis Cluster, keys in a multi-key script or transaction must obey the **same hash slot** rule; Lua cannot act as a cluster-wide transaction across shards.
- Script atomicity does not mean results are durable after crashes, replicated to every replica, or consistent with external business databases.

Any multi-command script should **validate arguments and key types before its first write command**, since a mid-script error leaves earlier writes intact.

## 4. Atomic Fixed-Window Model with String and Lua

### 4.1. Choosing Time Buckets

Suppose the limit is 5 requests per UTC minute, with key:

~~~text
rl:{user42}:login:bucket:28400000
~~~

Where:

- **rl** is the rate-limiter namespace.
- **{user42}** is a Redis Cluster hash tag so related keys for the same user can land in the same slot when needed.
- **login** is the route or operation type.
- **28400000** illustrates a bucket index from `floor(epochMillis / 60000)`. This illustrative number does not represent a specific date/time.

If all Java instances calculate buckets identically, every request for `user42` within a minute hits the same Redis key. At the next minute, the key changes and counting starts from 0.

Note: Java instances with skewed clocks can compute different buckets near boundaries. Synchronize trusted server clocks or use a unified time source in the design. Never accept raw timestamps or buckets from untrusted clients.

### 4.2. Making an Atomic Decision

The following script handles **one key**, one limit, and one TTL. When the key is absent, it creates a String counter = 1 with `PX` right inside `SET`. When present, it checks quota before calling `INCR`; rejected requests do not increment the counter.

~~~lua
-- KEYS[1]: bucket key precomputed by Java.
-- ARGV[1]: limit, positive integer, e.g., 5.
-- ARGV[2]: ttlMs, milliseconds remaining to keep bucket, > 0.
-- Return: {allowed, remaining, pttlMs}, allowed = 1 or 0.

local key = KEYS[1]
local limit = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[2])

-- Illustrative cap to avoid huge numbers, counter overflow, and errors.
if not limit or limit % 1 ~= 0 or limit < 1 or limit > 1000000 then
    return redis.error_reply('INVALID_LIMIT')
end
if not ttlMs or ttlMs % 1 ~= 0 or ttlMs < 1 then
    return redis.error_reply('INVALID_TTL')
end

local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'string' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

local raw = redis.call('GET', key)
if not raw then
    redis.call('SET', key, '1', 'PX', ttlMs)
    return {1, limit - 1, ttlMs}
end

local count = tonumber(raw)
local pttl = redis.call('PTTL', key)

if not count or count % 1 ~= 0 or count < 0 or pttl < 0 then
    return redis.error_reply('CORRUPT_LIMITER_STATE')
end

if count >= limit then
    return {0, 0, pttl}
end

local nextCount = redis.call('INCR', key)
return {1, limit - nextCount, redis.call('PTTL', key)}
~~~

**What is guaranteed under a healthy single primary:** script invocations targeting the same key are serialized by Redis; at most **limit** calls return `allowed = 1` over a bucket's lifetime, assuming nothing mutates/deletes the key outside the protocol. The script leaves no gap between `INCR` and `EXPIRE`.

**What is not guaranteed:** whether the downstream HTTP request succeeds, survival of counters across failovers, or allowing at most once when a client misses the response. Those require separate protocols.

### 4.3. Bucket TTL Must Tie to Window Boundaries

For a per-minute fixed window:

~~~java
long windowMs = 60_000L;
long nowMs = clock.millis();  // Trusted server-side clock.
long bucket = Math.floorDiv(nowMs, windowMs);
long windowEnd = Math.multiplyExact(bucket + 1L, windowMs);

// Add 1 second of grace for inspection or transport delay;
// old buckets are not reused because keys include the bucket index.
long ttlMs = (windowEnd - nowMs) + 1_000L;
String key = "rl:{user42}:login:bucket:" + bucket;
~~~

The TTL should keep the key alive until the end of its window. Setting a fixed **60 seconds from the first request** switches to a first-request window model, **no longer a minute-aligned fixed window**.

Grace does not extend quota usage into the new minute because the new minute uses a different key. However, large clock skew or delayed routing of previously bucketed requests can cause inaccurate decisions. Strict timing requirements call for an authoritative clock and ingestion point.

### 4.4. Interpreting Results and Retry-After

Suppose the script returns **{0, 0, 1500}**: the request is rejected and the bucket has 1.5 seconds of TTL left. Yet with **1 second of grace**, the actual quota reset is **windowEnd − now**, not necessarily `PTTL`. The application should compute **Retry-After** from the window boundary, rounding up to whole seconds and clamped non-negative:

~~~text
resetMs = max(0, windowEnd - nowMs)
retryAfterSeconds = max(1, ceil(resetMs / 1000))
~~~

Appropriate HTTP headers:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"code":"RATE_LIMITED","message":"Please retry later"}
~~~

Once quota is exhausted, requests can be rejected **without incrementing the counter**. This is a deliberate choice; another strategy counts rejected requests as well for abuse detection, in which case arrival metrics must be separated from granted-quota metrics.

### 4.5. Checking TTL and State Errors

Use read commands:

~~~redis
GET rl:{user42}:login:bucket:28400000
PTTL rl:{user42}:login:bucket:28400000
TYPE rl:{user42}:login:bucket:28400000
~~~

`PTTL` returns:

- **-2**: key does not exist.
- **-1**: key exists without an expiration.
- **0 or positive integer**: remaining lifetime in milliseconds.

If an active bucket reports `PTTL = -1`, that indicates a bug from another write path or legacy data missing a TTL. The script above returns **CORRUPT_LIMITER_STATE** so operations can detect it. Never assign an arbitrary TTL to a corrupt key, as doing so might accidentally grant extra quota or prolong a block.

## 5. Sliding Window Log: More Accurate at Boundaries, Higher Memory

Fixed windows allow double bursts on either side of a boundary. When policy demands "no more than 5 events in any continuous 60 seconds," use a **Sorted Set** storing each accepted request's timestamp.

### 5.1. Data Model

~~~text
Key    : rl:{user42}:login:sliding
Score  : millisecond timestamp of accepted request
Member : unique requestId within the deduplication scope
~~~

Example:

~~~redis
ZADD rl:{user42}:login:sliding 1700000000100 req-a
ZADD rl:{user42}:login:sliding 1700000000200 req-b
ZCARD rl:{user42}:login:sliding
~~~

Each decision must execute atomically: **prune expired events → check if requestId already exists → count → accept/insert or reject → set TTL**. Splitting these in Java allows concurrent requests to all see `ZCARD < limit` and all run `ZADD`.

### 5.2. Lua Script for Sliding Log

~~~lua
-- KEYS[1]: a Sorted Set on primary.
-- ARGV[1]: nowMs from trusted server time source.
-- ARGV[2]: windowMs (e.g., 60000).
-- ARGV[3]: limit (e.g., 5).
-- ARGV[4]: unique requestId; must not be empty.
-- Return {allowed, remaining, pttlMs, repeated}.

local key = KEYS[1]
local nowMs = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local requestId = ARGV[4]

if not nowMs or nowMs % 1 ~= 0 or
   not windowMs or windowMs % 1 ~= 0 or windowMs < 1 or
   not limit or limit % 1 ~= 0 or limit < 1 or limit > 1000000 or
   not requestId or requestId == '' then
    return redis.error_reply('INVALID_ARGS')
end

local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'zset' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

-- Left-open window: (nowMs - windowMs, nowMs].
local cutoff = nowMs - windowMs
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)

-- A previously admitted request does not consume quota again.
if redis.call('ZSCORE', key, requestId) then
    local n = redis.call('ZCARD', key)
    return {1, math.max(0, limit - n), redis.call('PTTL', key), 1}
end

local n = redis.call('ZCARD', key)
if n >= limit then
    return {0, 0, redis.call('PTTL', key), 0}
end

redis.call('ZADD', key, 'NX', nowMs, requestId)

-- Last event remains in window while elapsed <= windowMs.
-- Add grace to support inspection / cleanup delay.
redis.call('PEXPIRE', key, windowMs + 1000)
return {1, limit - n - 1, redis.call('PTTL', key), 0}
~~~

The script uses **requestId** as the member for idempotency while the event remains in the Sorted Set. Re-sending the same ID does not increase `ZCARD` or consume quota again.

Important limitations:

- `requestId` must be generated by a trusted side without collisions across principal, route, and deduplication window.
- Once an event is removed by `ZREMRANGEBYSCORE` or the key's TTL expires, Redis forgets the old `requestId`. To reject retries longer than the window, store separate dedup markers with appropriate TTLs or use a durable log.
- The script does not know whether the HTTP request succeeded after admission. Returning `allowed` for an old `requestId` only states that the rate limiter previously admitted that ID.
- If clocks across Java instances skew, scores may not reflect true chronological order. Pick a reliable clock source, monitor clock skew, and reject arbitrary client timestamps.
- With N events, memory is **O(N)** per key for the window limit; pruning expired elements and updating a Sorted Set costs more than a String counter.
- Rejected requests do not create new entries; to monitor blocked abuse attempts, emit a separate metric rather than inserting every blocked event into the quota set.

### 5.3. Calculating Quota Reopening Time

With a sliding log, when full, the next slot opens after **the oldest event in the window exits the window**, assuming nothing else changes. An implementation can call `ZRANGE 0 0 WITHSCORES` to get the oldest score and compute:

~~~text
waitMs = max(0, oldestAcceptedAt + windowMs - nowMs)
~~~

This value depends on the same window definition, trusted time, and score order; round appropriately in responses. **The PTTL of the whole Sorted Set is not the quota reset time**, because each entry exits the window at its own time.

### 5.4. When Should Sliding Log Not Be Used?

If the system has tens of millions of principals or limits of tens of thousands of requests per minute per principal, stored entries grow huge. Budget memory, network, script runtime, and scan/prune cost. Switch to an approximate sliding-window counter or token bucket depending on fairness requirements.

## 6. Token Bucket: Limiting Average Rate While Allowing Bursts

Token buckets typically suit APIs needing **short bursts while obeying a sustained rate**.

Definitions:

- **capacity C:** maximum tokens; e.g., 10 tokens.
- **refill rate r:** replenishment speed; e.g., 1 token/second.
- **cost:** tokens consumed per request; e.g., 1 token.
- **lastRefillTime:** most recent timestamp when refill was calculated.
- **availableTokens:** tokens remaining at that timestamp.

Formula at the new timestamp:

\[
tokens_{\mathrm{refilled}} = \min(C,\ tokens_{\mathrm{old}} + \max(0,\Delta t)\times r)
\]

If at least `cost` tokens remain, allow and subtract `cost`. Otherwise reject and return the estimated wait to accumulate enough tokens.

### 6.1. Why Must Refill and Token Deduction Be Atomic?

If two requests both read `availableTokens = 1`, both compute enough tokens exist, and both `HSET 0`, two requests are admitted for a single token. Therefore, refilling, checking cost, updating `tokens`/`lastRefillTime`, and refreshing TTL must run **in a single script**.

To avoid floating-point drift across repeated calculations, represent tokens in **integer units**, such as 1 token = 1,000 units. Then:

~~~text
capacityUnits = 10000    (10 tokens)
costUnits     = 1000     (1 token / request)
refillUnitsMs = 1        (1 unit / ms = 1 token / second)
~~~

Note this is an illustrative model with 1/1000 token resolution. Choose resolution so calculations stay safely within Lua/Redis's exact integer range without overflowing when multiplying intervals by rates.

### 6.2. Lua Script for Token Bucket with Hash

~~~lua
-- KEYS[1]: Hash key holding tokens and last_ms.
-- ARGV[1]: nowMs, trusted server time (ms).
-- ARGV[2]: capacityUnits, positive integer.
-- ARGV[3]: refillUnitsPerMs, positive integer.
-- ARGV[4]: costUnits, positive integer <= capacityUnits.
-- ARGV[5]: ttlMs >= ceil(capacity/refill), enough to retain state until full.
-- Return {allowed, unitsRemaining, retryAfterMs}.

local key = KEYS[1]
local nowMs = tonumber(ARGV[1])
local capacity = tonumber(ARGV[2])
local refill = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])
local ttlMs = tonumber(ARGV[5])

if not nowMs or nowMs % 1 ~= 0 or
   not capacity or capacity % 1 ~= 0 or capacity < 1 or
   not refill or refill % 1 ~= 0 or refill < 1 or
   not cost or cost % 1 ~= 0 or cost < 1 or cost > capacity or
   not ttlMs or ttlMs % 1 ~= 0 or
   ttlMs < math.ceil(capacity / refill) then
    return redis.error_reply('INVALID_ARGS')
end

-- Application must bound capacity, refill, and time intervals
-- so all arithmetic stays inside the safe integer range.
local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'hash' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

local data = redis.call('HMGET', key, 'tokens', 'last_ms')
local tokens = capacity
local lastMs = nowMs

if data[1] then
    tokens = tonumber(data[1])
    lastMs = tonumber(data[2])
    if not tokens or not lastMs then
        return redis.error_reply('CORRUPT_LIMITER_STATE')
    end
    if tokens < 0 or tokens > capacity or
       tokens % 1 ~= 0 or lastMs % 1 ~= 0 then
        return redis.error_reply('CORRUPT_LIMITER_STATE')
    end
end

local elapsed = math.max(0, nowMs - lastMs)
tokens = math.min(capacity, tokens + elapsed * refill)

local allowed = 0
local retryAfterMs = 0
if tokens >= cost then
    allowed = 1
    tokens = tokens - cost
else
    retryAfterMs = math.ceil((cost - tokens) / refill)
end

redis.call('HSET', key, 'tokens', tokens,
           'last_ms', math.max(nowMs, lastMs))
redis.call('PEXPIRE', key, ttlMs)
return {allowed, tokens, retryAfterMs}
~~~

This example intentionally uses integers and a Hash. In production, add explicit arithmetic bounds (ensuring capacity and products stay within Lua's exact integer range), test on your target Redis version, and choose a trusted clock. If `nowMs` jumps far into the future due to a bad clock, tokens refill too fast. If the clock moves backward, the script clamps `elapsed` to 0 and avoids moving `lastMs` backward, though that only mitigates risk rather than fixing a bad time source.

### 6.3. TTL Must Never "Gift" Tokens Early

If capacity is 10 tokens and refill is 1 token/second, an empty bucket needs 10 seconds to refill completely. Setting TTL to just 1 second lets the key disappear early, and a request after 1 second gets 10 fresh tokens immediately. Users can exceed the intended rate.

Simple design rule:

~~~text
TTL >= ceil(capacityUnits / refillUnitsPerMs)
~~~

Once the bucket has been inactive long enough to fully refill, expiring the key and reinitializing full capacity is valid. Add a small grace margin if tracking state; never let TTL or eviction drop keys before the bucket actually recovers.

Even with a proper TTL, **maxmemory eviction can delete state early**. A rate limiter acting as a critical defense needs suitable memory policies, instance isolation, and fallbacks so running low on RAM never turns into resetting everyone's quota.

### 6.4. Token Bucket vs. Sliding Window Log

| Criterion | Token Bucket | Sliding Window Log |
|---|---|---|
| Data stored | Tokens and last timestamp | One entry per still-active accepted request |
| Memory per key | Nearly O(1) | O(accepted requests within window) |
| Burst | Allows up to capacity | Strictly caps entries inside window |
| Average smoothness | Good thanks to continuous refill | Depends on request distribution |
| Retries of same request | Needs separate dedup to avoid spending tokens twice | Can use requestId as member during retention window |
| TTL | Must be long enough not to reset before full refill | Must outlive active entries; expired entries can be pruned |
| CPU cost | Nearly O(1) for a simple decision | Must maintain Sorted Set and prune expired entries |

## 7. Multi-Dimensional Limits: User, Tenant, and Endpoint

Real services often enforce simultaneous rules:

- **Per user:** max 10 requests/second.
- **Per tenant:** max 1,000 requests/second.
- **Per login endpoint:** max 5 attempts/minute per identity.
- **System-wide:** limit protecting the backend database.

If Java checks each limit via separate Redis commands:

~~~text
Check user -> deducted 1 quota
Check tenant -> quota exhausted -> reject request
~~~

We spent user quota for a request rejected by the tenant limit. If the contract requires **deducting quota only when all tiers allow**, check all of them and update atomically together.

### 7.1. Same Hash Slot: Multi-Key Checks in One Script

Example keys for `user42` sharing a hash tag:

~~~text
rl:{user42}:route:login:bucket:...
rl:{user42}:all-routes:bucket:...
~~~

If both share the same slot and reside on one Redis primary, Lua can:

1. Validate inputs, data types, and TTLs of all keys.
2. Read counters for both limits.
3. If **any** limit is full, return rejection without incrementing either.
4. If all pass, increment all inside the script and set TTLs on new keys.
5. Return per-dimension outcomes and the longest required wait time.

Still verify errors on commands that might halt the script after partial writes. Validate types and conditions before the first write; if multiple keys could hold corrupt state, check all before mutating.

### 7.2. Different Hash Slots: No Cluster-Wide Lua Transactions

A quota for **user42** and a tenant-wide quota for **tenant7** typically use different hash tags. Redis Cluster cannot execute one atomic Lua script across two different slots.

Architectural choices:

- **Appropriate partitioning:** if all related limits belong to one tenant, co-locating that tenant's keys in one slot may work, provided you evaluate hot-shard risk.
- **Tiered limits:** a tenant limiter at the gateway and per-user limiters at services; accept deducting upstream quota even if downstream rejects, if the contract allows.
- **Reservation/commit/compensation:** reserve quota with a timeout, then confirm or refund—adds protocol complexity requiring timeout, retry, and reservation-state handling.
- **Authoritative coordinator:** when global multi-dimensional atomicity is mandatory, use a dedicated quota-distribution service or transactional store.

Never run **`MGET/GET` across shards followed by separate `INCR`s** and claim all limits are checked atomically.

### 7.3. Hot Keys and Load Distribution

A single system-wide key can become a bottleneck even in a Redis Cluster with many primaries; all requests for that limiter contend on one slot. Splitting quota across shards can reduce accuracy because shards no longer share one atomic counter.

Trade off between **global accuracy, throughput, latency, and fairness scope**. When sharding quotas, explicitly document possible over-admission and quota-reallocation behavior. Never market an approximate scheme as a hard cap.

## 8. Retries, Idempotency, and "Admitted but Client Timed Out"

### 8.1. Timeout Does Not Mean the Decision Failed

~~~mermaid
sequenceDiagram
    participant J as Java API
    participant R as Redis primary
    J->>R: EVAL rate limiter
    R->>R: Check and consume 1 slot
    R--xJ: Response lost on network
    Note over J: Unknown whether request was admitted
    J->>R: Retry EVAL for same request
    R->>R: May consume a second slot
~~~

If a rate limiter merely counts, **retries spend quota a second time**. Near the limit, a retry can be rejected even though the first call was admitted, producing confusing results and poor UX.

### 8.2. Distinguishing requestId and userId

- **userId/tenantId/IP:** identifies the quota bucket.
- **requestId or idempotency key:** identifies *the same logical operation* retried multiple times.
- **correlationId/tracing ID:** for observability; only usable as an idempotency key if assigned and preserved under a strict retry contract.

Generating a new `requestId` on each retry fails to stop double-deduction. Conversely, reusing one `requestId` across distinct operations can wrongly skip legitimate new requests.

### 8.3. Handling Idempotency in Redis

With a sliding window, `requestId` can serve as the Sorted Set member; the script in section 5 returns **repeated = 1** if previously admitted and still in the window.

With fixed window or token bucket, use a companion key:

~~~text
rl:{user42}:login:bucket:<bucketId>
rl:{user42}:dedup:<requestId>
~~~

Both keys share a hash tag on the same slot; a single Lua script checks **dedup first**, then checks quota, writing the dedup marker and updating the counter only when admitted. Set the marker TTL **at least as long as the possible retry window**, balanced against memory and security risk.

The marker should store the **original decision**, such as accepted status and return metadata, so repeated requests get stable answers. Retaining full business results belongs to broader business idempotency, which may require a more durable store.

Remember the limit: a Redis failover can lose both counters and unreplicated/unpersisted markers. Idempotency backed solely by Redis without sufficient durability **does not guarantee exactly-once across all failures**.

### 8.4. Admission Differs from Business Success

Rate limiters usually grant permission **before** entering business logic. If processing later returns HTTP 500, should quota be refunded?

Two valid policies that must be chosen upfront:

- **Attempt-based:** passing the limiter spends quota whether business logic succeeds or fails. Simple to implement; fits anti-abuse and load protection.
- **Success-based:** quota is spent only when business work completes. Requires controlled reservation and confirm/refund flows; across a separate DB and Redis, no default atomic transaction spans both.

Never automatically run `DECR` whenever an HTTP response fails—that risks double-refunds, erroneous refunds after retries, or breaking limits under concurrent steps. For success-based quotas, build explicit reservations with IDs, states, deadlines, and idempotent settlement.

## 9. TTL and Time: Common Sources of Drift

### 9.1. Setting TTL by Algorithm

| Algorithm | TTL Rule | Bugs When Configured Wrong |
|---|---|---|
| Clock-aligned fixed window | Retain bucket through end of window, optionally plus grace | Setting 60s from first hit keeps old bucket past boundary (harmless if keys differ by bucket), while too short resets mid-window |
| First-request fixed window | TTL = window length from creation | Calling EXPIRE on every request turns it into an unintended sliding expiration |
| Sliding log | Retain key until in-window entries expire | Too-short TTL drops entries that still belong in the window |
| Token bucket | TTL at least equal to full refill time from empty | Early expiration refills full capacity prematurely |
| Dedup marker | Retain at least over the retry horizon/contract window | Early expiration causes retries to be double-counted |

### 9.2. Clocks and Bucket Boundaries

If Java instance A is 800 ms fast and instance B is 800 ms slow, the same physical instant can map to two different minute buckets. Mitigations include:

- Synchronize trusted service clocks, monitor drift, and alert.
- For strict needs, anchor time decisions at a single gateway/coordinator or use Redis primary `TIME` when architecture and Redis version allow.
- Test right around window boundaries, clock steps, and host migrations.
- Never trust self-reported timestamps from browsers/apps to decide quotas.

The illustrative scripts receive **nowMs or bucket keys** from a trusted Java tier. When opting to read **`TIME` inside Redis scripts**, verify support and Redis Cluster key design: scripts must declare and access only keys passed via **`KEYS`**, never dynamically deriving keys in unknown hash slots.

### 9.3. TTL Can Be Stripped or Kept Depending on the Command

Not every write command handles TTL the same way. For Strings, a plain **`SET`** replaces existing TTL unless expiry options are passed; **`INCR`** on a String with a TTL generally preserves expiration. For Hashes, updating fields via **`HSET`** does not automatically reset the whole key's TTL.

Test the exact commands you use rather than guessing from command names. When initializing state and TTL together, use **`SET ... PX`** or a verified script/transaction.

### 9.4. Eviction Breaks Limits Even When TTL Is Right

When Redis memory fills and the eviction policy evicts rate-limiter keys, the next request sees an empty state and receives a fresh quota. That is over-admission from lost state, not a TTL bug.

For limiters guarding logins, OTPs, expensive operations, or security:

- Separate limiter workloads from evictable caches so suitable memory policies apply.
- Limit principals/keys created from untrusted inputs.
- Monitor `used_memory`, `evicted_keys`, `rejected_connections`, and persistence health.
- Define rejection or fallback behavior when state cannot be preserved.
- Provision Redis for expected cardinality and peak traffic, and test under memory pressure.

## 10. Redis Cluster, Sentinel, and Replicas: Topology Limits on Atomicity

### 10.1. Every Admission Decision Must Read Authoritative State

A Redis replica may lag behind `INCR`/`HSET`/`ZADD` just acknowledged by the primary. Never follow a **read quota from replica → decide allow → write primary** flow, because concurrent requests can read the same stale state and all be admitted.

Quota writes and decision scripts must route to the **primary owning the key** per topology. Replica reads may serve best-effort reporting if lag is acceptable, never hard quota enforcement.

### 10.2. Redis Cluster and Hash Tags

In Redis Cluster:

~~~text
rl:{user42}:login:bucket:28400000
rl:{user42}:dedup:req-001
~~~

Both keys use the **{user42}** hash tag, placing them in the same slot for multi-key scripts. Never lump all users under `{allUsers}`, which pins everything to one shard and creates a bottleneck.

During slot migrations (resharding) or failovers, the Java client must handle `MOVED`/`ASK`, topology refresh, and script caching on the new primary. **`EVALSHA` can return `NOSCRIPT`** if the new server lacks the script in its cache; the client should fall back to `EVAL` or reload safely.

Never assume a single Redis instance represents all keys in a Cluster; multi-dimensional keys must respect slot rules.

### 10.3. Failover Can Lose Acknowledged Counters

Scenario:

1. Primary runs the script, bumps quota from 99 to 100, returns allowed.
2. Replica has not yet received the change.
3. Primary crashes; replica is promoted.
4. State reverts to 99; one more request can be admitted.

**Atomicity during script execution does not promise zero write loss across failovers.** Redis replication is normally asynchronous. Commands like **`WAIT`** help wait for replica receipt under command semantics, yet do not turn Redis into a consensus system surviving all writes or guarantee fsync durability.

If the requirement is "never admit more than 100, even if a Redis primary dies," evaluate whether standalone Redis suffices or if a stronger authoritative/durable quota store is needed. Most standard APIs accept a measured, bounded over-admission risk with appropriate mitigations.

### 10.4. Blocking Writes When Replicas Are Insufficient Reduces Risk

Redis provides settings tied to minimum replica counts and maximum replication lag to make primaries reject writes when replication is unhealthy. These reduce the risk of writing while replication is broken, yet **do not guarantee strong consistency**. Still verify potential write loss on failover and define how the application behaves when Redis rejects writes.

### 10.5. Multi-Region Rate Limiters

Two regions each running an independent Redis while both advertising "100 requests/minute globally" can admit up to ~200 without quota splitting or sync. Trade-offs of available options:

- A global coordinator/quota service: more accurate, adds latency and network dependency.
- Regional quota allocation: good performance, but users switching regions or unused regional allocations reduce efficiency.
- Eventual sync or CRDT counters: easier to scale, allows temporary over-admission during divergence without tighter controls.
- Redis Cluster **does not create cross-cluster/cross-region transactions**.

## 11. Integrating from Java via a Consistent Interface

### 11.1. Designing a Result Type Instead of Returning Boolean

A limiter should return:

~~~java
record RateDecision(
    boolean allowed,
    long remaining,
    long retryAfterMillis,
    String policyName
) {}
~~~

Callers need rejection reasons, remaining quota, and retry wait times to emit HTTP 429s, record metrics, and inform clients. If a script returns `PTTL`, the adapter must distinguish `PTTL` from the algorithmic reset time rather than conflating them.

### 11.2. Illustrative Spring Data Redis Adapter

The snippet below illustrates calling the **fixed-window script from section 4** via `StringRedisTemplate`. The script body is loaded into `LUA_FIXED_WINDOW` from application resources; the snippet focuses solely on integration.

~~~java
import java.time.Clock;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class FixedWindowLimiter {
    private final StringRedisTemplate redis;
    private final Clock clock;
    private final DefaultRedisScript<List> script;

    public FixedWindowLimiter(
            StringRedisTemplate redis,
            Clock clock,
            String luaFixedWindow) {
        this.redis = redis;
        this.clock = clock;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(luaFixedWindow);
        this.script.setResultType(List.class);
    }

    public RateDecision allow(
            String trustedPrincipal,
            String route,
            long limit,
            long windowMs) {

        // Simple example: only accept principal and route already
        // normalized by the auth/application layer.
        long now = clock.millis();
        long bucket = Math.floorDiv(now, windowMs);
        long end = Math.multiplyExact(bucket + 1L, windowMs);
        long ttl = Math.addExact(end - now, 1_000L);

        String key = "rl:{" + trustedPrincipal + "}:" +
                     route + ":bucket:" + bucket;
        List<?> parts = redis.execute(
            script,
            List.of(key),
            Long.toString(limit),
            Long.toString(ttl)
        );
        if (parts == null || parts.size() != 3) {
            throw new IllegalStateException("Invalid Redis limiter result");
        }

        boolean allowed = ((Number) parts.get(0)).longValue() == 1L;
        long remaining = ((Number) parts.get(1)).longValue();

        // Reset follows the fixed window; script PTTL includes extra grace.
        long retryAfter = allowed ? 0L : Math.max(0L, end - now);
        return new RateDecision(allowed, remaining, retryAfter, "fixed-window");
    }
}
~~~

This snippet is an academic illustration for reading structure; production use requires validating **windowMs > 0**, bounding key length/charset, handling Redis exceptions, library-appropriate script serialization, synchronized clocks, and overflow-safe math. In distributed apps, verify **trustedPrincipal** truly originates from authentication, not arbitrary parameters from HTTP clients.

**Idempotency note:** the fixed-window script in section 4 does not take `requestId`. If clients retry when outcomes are unknown, quota can be deducted twice. Implement the dedup extension from section 8 when the contract requires it.

### 11.3. Enforcing Decisions in an HTTP Filter/Gateway

In Spring Boot, rate limiting can live in a Filter, HandlerInterceptor, gateway, or service layer:

~~~java
RateDecision decision = limiter.allow(
    authenticatedUserId, "login", 5, 60_000
);

if (!decision.allowed()) {
    long seconds = Math.max(
        1L, (decision.retryAfterMillis() + 999L) / 1000L
    );
    response.setStatus(429);
    response.setHeader("Retry-After", Long.toString(seconds));
    return;
}

chain.doFilter(request, response);
~~~

This is Servlet-style pseudocode; actual variable names and filter signatures depend on the framework. If a request passes multiple policies, the gateway/service must order checks and decide whether multi-policy deduction must be atomic.

### 11.4. Explicit Error Handling Configuration

Never use a blanket catch returning **allowed = true** for every Redis failure. Categorize errors:

| Error | Impact | Possible Response |
|---|---|---|
| Redis timeout, unknown whether script ran | Uncertain decision; retries may deduct again | Deduplicate by requestId, block/shed load per policy |
| Script returns `INVALID_ARGS` | Caller or config bug, not quota exhaustion | Fix bug, alert; do not blindly allow |
| `CORRUPT_LIMITER_STATE` | Wrong key type, missing TTL, or corrupt state | Protect route per policy, investigate other writers |
| Primary failover / `MOVED` / `NOSCRIPT` | Topology or script cache changed | Reconnect/reload per client rules, consider idempotent retry |
| Redis out of memory or rejecting writes | Cannot persist limiter state | Choose business-appropriate fail-open/fail-closed, alert |
| Replica lag | Reports may be stale | Never use replicas for admission decisions |

## 12. Fail-Open or Fail-Closed When Redis Fails?

No single choice fits every endpoint.

**Fail-open:** allow requests through when the limiter is down. Increases availability for low-risk flows, but risks overloading the backend or leaving abuse unchecked.

**Fail-closed:** reject or ask clients to retry when quota cannot be checked. Protects limits strictly, but can cause broader outages if Redis fails.

Risk-based examples:

| Endpoint | Potentially Suitable Policy | Reason |
|---|---|---|
| Low-cost catalog page reads | Bounded fail-open at gateway | Preserve availability, monitor backend load |
| Login, OTP sends, recovery code attempts | Typically fail-closed or tight fallback limits | Prevent brute force and abuse |
| Heavy report generation | Fail-closed or controlled queue | Protect CPU/DB |
| Per-call billable APIs | Rely on authoritative quota/billing store | Never turn limiter errors into free calls |
| Standard public APIs | Combine Redis limiter with edge limits | Reduce stampede risk when Redis fails |

If using an in-JVM fallback limiter, each instance only sees its own traffic. Eight instances granting separate quotas multiply total capacity by eight. Document this explicitly as **temporary load shedding**, not an exact global quota.

## 13. Handling Abuse and Proper Identity/Key Design

### 13.1. Who Is "One User"?

- **Logged-in user:** use the authenticated ID.
- **API key:** use the gateway-verified key identifier; never put raw secrets in key names.
- **Tenant:** use the system-confirmed tenant ID.
- **Anonymous traffic:** can use IP resolved via trusted proxies, or combine device/session signals with appropriate caps.
- **Endpoint:** use normalized route templates to avoid creating separate buckets for URLs containing dynamic IDs.

Never trust **X-Forwarded-For** directly from the Internet without configuring a trusted reverse-proxy list; clients can spoof IPs to rotate buckets. Never interpolate raw user strings into keys without checking length, charset, normalization, and cardinality.

### 13.2. Preventing Key Explosion

Attackers can send millions of fake principals, forcing Redis to allocate millions of keys. TTL alone cannot stop instantaneous memory spikes.

Safeguards:

- Limit key cardinality via authentication, normalization, proper identifier hashing, and bounded TTLs.
- Use edge/WAF or anti-abuse layers in front of Redis when needed.
- Separate anonymous quotas from authenticated ones and cap new key creation rates.
- Secure Redis with ACLs, TLS, network isolation, and internal data protections.
- Never log raw tokens, session secrets, or sensitive personal data just to troubleshoot rate limiting.

### 13.3. Never Let Clients Choose Limits or TTLs

If a client supplies `limit = 1000000` or `ttlMs = 1`, the limiter is effectively disabled. Load these parameters from trusted service/gateway configuration; reject anomalous inputs before calling Redis. Script-level type/range checks serve only as defense in depth.

## 14. Operational Observability and Proof of Correctness

### 14.1. Key Metrics

| Metric | Purpose |
|---|---|
| `limiter_requests_total{policy,decision}` | Admit vs. block ratio |
| `limiter_script_errors_total{policy,type}` | Script errors, key-state corruption, or config bugs |
| `limiter_latency_seconds{policy}` | Decision latency p50/p95/p99 |
| `limiter_timeouts_total` | Cases where script execution is unknown |
| `limiter_dedup_hits_total` | Retries hitting an existing `requestId` |
| `limiter_backend_fallback_total{policy}` | Rate of fail-open/fail-closed or fallback limiter use |
| `limiter_ttl_invalid_total` | Detects buckets with `TTL = -1` or invalid values |
| `limiter_allowed_over_limit_total` | Measured violations in workloads/tests with ground truth |
| `redis_evicted_keys` / `used_memory` | Risk of premature state loss due to memory pressure |
| `redis_replication_health` | Failovers, link status, and lag affecting quotas |
| `limiter_hot_keys` / `key_cardinality` | Detects skew and key-explosion attacks |

Never place high-cardinality **userId, IP, or requestId** directly in metric labels. Use bounded labels like policy, route, tenant tier, or anonymized groups.

### 14.2. An "Accurate Count" Requires Controlled Verification

Start with an absent limiter key, send 1,000 concurrent requests with limit 100, sufficient TTL, and a healthy Redis primary. Under a policy admitting each request at most once, with no retries or failures, expect:

~~~text
accepted = 100
rejected = 900
GET bucket = 100
PTTL bucket > 0
~~~

If using a policy that counts rejected requests too, the counter value differs and test assertions must adjust. If clock ticks or TTL flip buckets mid-test, you cannot draw conclusions from one key alone; pin the window or record each request's bucket.

Every test report should state **preconditions**, **unique requests**, **received decisions**, and **unknown-outcome calls**. Never lump timeouts into rejected and declare the system safe.

## 15. Concurrency, TTL, and Failure Test Scenarios

| Scenario | How to Trigger | What to Verify |
|---|---|---|
| 1,000 concurrent requests | Multiple Java threads/processes hitting one key | No more than `limit` allowed in the same bucket on a healthy primary |
| Fixed-window boundary | Send bursts on both sides of a minute boundary | Understand 2× burst potential and verify chosen model |
| Crash between INCR and EXPIRE | Test legacy two-command version | Can leave keys without TTL; new script prevents this |
| Abnormal TTL | Seed wrong key type or missing TTL | Script returns controlled error and fires alerts |
| Retry with same requestId | Replay after simulated timeout | With dedup, quota is not spent twice within commitment bounds |
| Token bucket refill | Drain bucket, simulate elapsed time | Tokens refill at expected rate and cap at capacity |
| Token bucket key expiry | Let key expire after full refill | Reinitializing at full capacity is valid |
| Sliding window contention | Concurrent arrivals right at cutoff | `ZCARD` and accepted count never exceed window limit |
| Redis primary failover | Disrupt node in test environment | Measure counter loss and error policy |
| Replica lag | Delay or block replication in test | Decisions still run on primary |
| Redis Cluster resharding | Move slot in lab environment | Client handles MOVED/ASK, routes script to right slot, never writes wrong node |
| Hot key / memory pressure | Ramp QPS on one tenant, cap lab memory | Observe p99, evictions, backpressure, and system-wide impact |
| Clock skew | Skew two Java instances across boundary | Detect split buckets; adjust time-source rules |
| Downstream DB failure | Limiter admits, business work fails | Attempt-based/success-based policy stays consistent, no arbitrary refunds |

Run destructive experiments **only in authorized lab environments**, since network faults, killing primaries, and memory stress disrupt live traffic. Only run tests aligned with this step's scope; deeper academic QA and advanced exercises can follow later.

### 15.1. Multi-Instance Java Test

Spin up two or more instances pointing to the same Redis with the same identity, route, and policy. Set limit to 50/second and have each instance send 100 requests in the same window. With no script errors, at most 50 total admissions may occur—proving shared state and atomic execution in Redis.

If each instance admits 50 (100 total), the limiter is likely sitting in local memory, keys diverge, routes/buckets differ, or policies do not share the same state store.

### 15.2. Ambiguous Outcome Test

Let Redis execute the script, drop the response before Java receives it, and retry with the same `requestId`. With sliding log or dedup, confirm quota is spent only once during marker retention, even across two client calls.

If Java does not preserve a stable `requestId` across retries, document that **remaining design limitation** rather than claiming duplicate protection.

## 16. Real-World Scenario: Protecting a Login API

A Java service has eight instances, a Redis Cluster, and three rules:

1. Max **5 login attempts/minute** per normalized account.
2. Max **30 attempts/minute** per IP resolved by a trusted proxy.
3. Max **500 attempts/minute** across the entire gateway to protect the auth backend.

### 16.1. Design Analysis

**Account limit** uses atomic fixed window or sliding log depending on burst tolerance. Key by normalized ID/account—never passwords, tokens, or arbitrarily long strings.

**IP limit** uses a separate key; you cannot assume the account key and IP key share a hash slot. Checking two limiters sequentially means a request can spend IP quota and then be rejected by the account limit (or vice versa). This is a valid **attempt-based** behavior if documented; "spend all quotas only if all allow" requires a different transaction/partitioning design.

**Gateway-wide limit** is a hot key; placing one global key in Cluster can create a bottleneck. Consider a dedicated gateway-tier limiter or splitting quota across gateway instances/regions with defined precision bounds.

**Redis errors:** for login, prefer strict policies like fail-closed or an edge fallback limiter; never silently drop limits on Redis timeouts. Be careful not to turn a total Redis outage into locking out all customer logins without a recovery/degraded path.

### 16.2. Request Processing Order

~~~mermaid
flowchart TD
    A[Login request] --> B[Normalize identity/IP from trusted source]
    B --> C[Check edge / IP limiter]
    C -->|Rejected| X[HTTP 429 + Retry-After]
    C -->|Passed| D[Check account limiter on Redis primary]
    D -->|Rejected| X
    D -->|Passed| E[Perform authentication]
    E --> F[Return result; record metrics]
    D -->|Redis error| G{Error policy?}
    G -->|Fail-closed| H[503 or appropriate operational error]
    G -->|Fallback| I[Bounded fallback limiter]
~~~

When Redis errors, returning **503 Service Unavailable** can be appropriate since quota cannot be evaluated; HTTP **429** should reflect a genuine decision that quota was exceeded. Avoid returning 429 simply because Redis broke, misleading clients about the cause. You can attach `Retry-After` to 503 per retry policy, without claiming it represents a verified quota reset.

### 16.3. Three Notable Contention Cases

**Case A — 20 requests for one account right across the boundary:** a fixed window can admit up to 10 total across two adjacent windows. If security cannot allow that burst, use a sliding log or token bucket with `capacity = 5` and an appropriate refill rate.

**Case B — Java times out after Redis grants quota:** retry with the same `requestId` if the protocol requires counting once. If attempt-based limiting wants to count every physical arrival, explicitly define whether a replay counts as a new attempt.

**Case C — Redis failover drops counters:** a few extra attempts beyond the nominal limit may slip through. If unacceptable, strengthen state/decision authority or add enforcement backed by stronger durability. Never treat Lua atomicity as a cure for failover state loss.

## 17. Common Mistakes and How to Spot Them

1. **Using GET then SET to increment counters.** Concurrent requests read stale values, losing updates.
2. **Calling INCR then EXPIRE separately and calling it fully atomic.** Crashing in between creates keys without TTL.
3. **Refreshing EXPIRE on every request in a fixed window.** Steady senders can stay blocked longer than intended because the window never expires.
4. **Checking count only before INCR.** Concurrent requests pass the check on stale reads and exceed quota.
5. **Advertising fixed window as a limit on any continuous 60 seconds.** Fails across bucket boundaries.
6. **Token bucket TTL shorter than full refill time.** Key expiration prematurely restores full quota.
7. **Sliding log forgetting to prune exited entries.** Quota fails to recover on time and memory grows.
8. **Reusing the same requestId across two independent actions.** Deduplication wrongly suppresses a valid new action.
9. **Retrying after timeout without tracking prior admission.** Can consume quota twice.
10. **Reading replicas to decide allow.** Replication lag exposes stale counters to concurrent callers.
11. **Multi-key Lua across different hash slots in Redis Cluster.** Violates topology rules for script execution.
12. **Assuming MULTI/EXEC rolls back all errors.** Earlier commands in the transaction remain committed.
13. **Assuming WAIT or AOF prevents counter loss in every failover.** Must evaluate ACKs, fsync, replication, failover rules, and RPO.
14. **Automatically calling DECR when business logic fails.** Risks duplicate refunds or artificially inflating quota.
15. **Setting all endpoints to fail-open on Redis errors.** Exposes logins to brute force or overloads databases.
16. **Rate-limiting by unverified X-Forwarded-For.** Clients spoof headers to rotate buckets continuously.
17. **Embedding userId in metric labels.** Metric cardinality explodes.
18. **Watching only HTTP 429 rates.** Low 429s may mean limiter state is constantly evicted, not low traffic.

## 18. Self-Check Questions

1. Why does atomic `INCR` not solve missing TTLs when `EXPIRE` runs as a separate command?
2. When two concurrent requests both observe `count = limit − 1`, how many requests can a `GET → if → INCR` pattern admit? How do you fix it?
3. How many requests can a 5/minute fixed window allow in a 200 ms span straddling two minutes? Why?
4. If a bucket has 10 tokens, refills 1 token/second, and has a 2-second TTL, what anomaly can appear after draining all tokens?
5. Why does a sliding window log need a unique `requestId`, and over what timeframe does it handle retries?
6. Under what conditions can a Lua script on Redis Cluster not update two limiter keys together?
7. If a Redis primary ACKs an increment script but fails over before the replica receives it, what can happen?
8. Why are quota reads from replicas generally unsuitable for hard limits?
9. Why should `Retry-After` not equal `PTTL` when a fixed-window key includes grace past the window end?
10. If a Java client times out after `EVAL`, can you conclude the request was rejected? What should be checked?
11. Account and IP quotas sit on two shards: can two independent `EVAL` calls guarantee deducting both or neither?
12. When should you fail-open versus fail-closed? Apply this to product reads, logins, and payments.

### Practice Exercise

Design a Java rate-limiter system for a report-export API requiring: at most 20 requests/minute/tenant, no more than 3 concurrent running jobs per tenant, and a Redis Cluster with two primaries. Describe:

- **Time-based limit** (fixed window, sliding log, or token bucket) and rationale.
- **Concurrent running job cap** is a different problem from incoming request rate; it needs bounded permits/leases, release on completion or worker death, and fencing if work outside Redis continues.
- Hash tags to place keys requiring atomic updates in the same slot, or a coordination protocol if split across slots.
- A Java adapter returning allowed/rejected, TTL, wait time, and handling retries when Redis outcomes are uncertain.
- Policy if Redis restarts, replicas lag, or failover occurs while jobs are running.
- A test with 200 concurrent requests and crash drills before/after acquiring a permit.

Write measurable acceptance criteria. For example, with a healthy primary and no out-of-model faults, accepted requests per bucket never exceed 20; valid active job permits never exceed 3. Explicitly list guarantees that can still be violated during failover or worker stalls.

## 19. Redis Rate Limiter Implementation Checklist

- [ ] Policy clearly defines identity, route, time window, burst, limits, and how requests are counted.
- [ ] Appropriate algorithm (fixed window, sliding log/counter, or token bucket) selected for required fairness.
- [ ] Every read–check–update decision on a limiter runs atomically on the primary.
- [ ] Scripts validate inputs and state before writing, handling type and TTL errors cleanly.
- [ ] TTL matches the algorithm; buckets neither reset early nor linger past intended lifetimes.
- [ ] Clocks/buckets are determined by trusted server tiers with clock-skew monitoring.
- [ ] Retries after timeout follow an idempotency policy or are intentionally counted as new attempts.
- [ ] For multi-quota checks, slot transaction boundaries and downstream-rejection behavior are understood.
- [ ] Stale replicas without freshness guarantees are never used to grant quota.
- [ ] Counter/dedup-marker loss under failover, persistence, and eviction has been assessed.
- [ ] Java client sets timeouts, topology refresh, `NOSCRIPT`/`MOVED`/`ASK` handling, and proper HTTP 429 responses.
- [ ] Fail-open/fail-closed behavior is chosen per endpoint and business risk.
- [ ] Principals/IPs/routes are normalized and verified; arbitrary inputs cannot generate unbounded keys.
- [ ] Metrics track allowed/rejected, dedup hits, script errors, timeouts, TTL issues, evictions, and latency.
- [ ] Tested under concurrent load, window boundaries, TTL behavior, ambiguous retries, Redis failover, and Cluster resharding.
- [ ] Documented runbooks, RPO limits, fault isolation, and production acceptance criteria.

**Remember:** a correct rate limiter must simultaneously uphold **atomicity of quota decisions**, **time and TTL semantics**, and **rules for retries, network faults, and failovers**. Redis makes fast decisions on a single primary or hash slot, yet does not automatically deliver cross-shard transactions, business idempotency, or zero state loss across every failure.
