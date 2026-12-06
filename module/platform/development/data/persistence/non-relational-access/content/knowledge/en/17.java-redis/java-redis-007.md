# Lua Scripts for Atomic Operations and Execution Resource Limits

## Learning Objectives

After this lesson, you will be able to:

- Explain **why a Redis Lua script combines multiple commands into an execution unit immune to interleaving**, and distinguish that from rollback, durability, replication, and cross-system transactions.
- Use `EVAL`, `EVALSHA`, `SCRIPT LOAD`, `KEYS`, `ARGV`, `redis.call`, and return types to design parameterized scripts.
- Write a version/status **compare-and-set (CAS)** script, a **fixed-window rate limiter**, and understand idempotency limits under timeouts.
- Identify atomicity boundaries on **a single Redis instance**, **hash-slot** constraints in Redis Cluster, and cases where invariants cannot be protected across MongoDB/Cassandra/Neo4j.
- Enforce **CPU, execution time, memory, collection size, and command count limits** so scripts do not stall Redis; monitor and handle runaway scripts.
- Invoke scripts from Java using **Lettuce** and **Spring Data Redis**, map replies into domain types, and handle `NOSCRIPT`, unknown outcomes, and retries.
- Test scripts against real Redis: atomicity, conflicts, TTL, key types, multi-key behavior, mid-script failures, and failovers.

## 1. Context: Why Use Lua When Redis Already Has Atomic Commands?

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications access multiple NoSQL models: document via MongoDB, key-value via Redis, wide-column via Cassandra, and graph via Neo4j. This lesson belongs to the **Java and Redis** chapter and focuses on a specialized technique: running **Lua scripts inside Redis** when a business operation must conditionally read and atomically update related data.

Example: an equipment monitoring system stores a Redis Hash:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE version 7
~~~

Admin A wants to transition `ACTIVE -> MAINTENANCE`, while Admin B wants `ACTIVE -> DISABLED`. If each Java instance runs:

~~~text
A: HGET version -> 7          B: HGET version -> 7
A: HGET status  -> ACTIVE     B: HGET status  -> ACTIVE
A: check in Java              B: check in Java
A: HSET status MAINTENANCE
A: HINCRBY version 1
                               B: HSET status DISABLED
                               B: HINCRBY version 1
~~~

both requests may believe they succeeded. `version` becomes 9, yet the final status fails to reflect that B acted on a stale snapshot. When Java runs an unprotected command sequence, individually atomic Redis commands still do **not make the overall sequence atomic**.

### 1.1. Three Ways to Express the Same Intent

| Approach | Strengths | Limitations |
| --- | --- | --- |
| `HGET` → Java check → `HSET` | Easy to write and debug | Race window between read and write |
| `WATCH` + `MULTI/EXEC` | Optimistic concurrency verifying watched keys stayed unchanged | Must bind one connection; incurs round trips and conflict retries |
| Short Lua `EVAL` script | Conditional read and write in one server-side execution | Script blocks other commands on the event loop; no runtime-error rollback |

When **a single built-in atomic command suffices**, avoid Lua:

~~~redis
INCRBY heartbeat:factory-a:pump-07:count 1
HINCRBY device:factory-a:pump-07 heartbeatCount 1
SET claim:factory-a:pump-07 op-117 NX EX 30
~~~

Never pick a script simply because “Lua seems more powerful”. Use scripts when you must combine **conditional checks + multiple operations** that no single built-in Redis command provides.

### 1.2. What Lua Scripts Guarantee vs Do Not Guarantee

~~~mermaid
flowchart LR
    A[Java Client A] --> Q[Redis event loop]
    B[Java Client B] --> Q
    Q --> S[Script A: read, check, write]
    S --> C[Client B's command runs only after Script A finishes]
~~~

Within a single Redis instance, while a script executes, no other commands **interleave between the Redis commands called by that script**. This *isolation/atomic execution* is very useful.

However, **execution atomicity is not a rollback-capable transaction**. If a script writes one key and then hits a runtime error writing another key, the write performed before the error **is not automatically reverted**. Nor does a script provide:

- Disk fsync or durability across every crash scenario.
- ACKs from all replicas or read-your-writes on every replica.
- Atomicity spanning **multiple Redis Cluster hash slots**.
- Atomicity between Redis and MongoDB, Cassandra, Neo4j, HTTP services, or message brokers.
- Idempotency for the same operation retried after a timeout.
- Unlimited scalability for CPU-intensive algorithms.

This is the most important design boundary in this lesson.

## 2. How Lua Execution Works Inside Redis

### 2.1. `EVAL` and Parameter Structure

General command syntax:

~~~text
EVAL <script> <numkeys> <key1> ... <keyN> <arg1> ... <argM>
~~~

Inside Lua:

- `KEYS[1]` through `KEYS[N]` hold **key names** declared by `numkeys`.
- `ARGV[1]` onward hold **argument values**, and should not smuggle hidden key names.
- `redis.call("COMMAND", ...)` executes a Redis command and raises a Lua error if Redis returns an error.
- `redis.pcall("COMMAND", ...)` returns an error object so the script **can inspect it**, though it does not undo prior writes.
- `return` converts a valid Lua result into a RESP reply sent back to the client.

Read-only script example:

~~~redis
EVAL "return redis.call('GET', KEYS[1])" 1 greeting:factory-a
~~~

Seed data and invoke:

~~~redis
SET greeting:factory-a "Xin chao"
EVAL "return redis.call('GET', KEYS[1])" 1 greeting:factory-a
~~~

The `1` immediately after the script means **one key**, not the argument count. Inside Lua, `KEYS[1]` is `greeting:factory-a`. Never pass key names inside `ARGV` expecting Redis Cluster to know which keys the script touches.

### 2.2. Separating Keys from Business Values

Example:

~~~text
KEYS[1] = device:factory-a:pump-07
ARGV[1] = 7
ARGV[2] = ACTIVE
ARGV[3] = MAINTENANCE
~~~

**Key names** define the Redis resource scope known before execution—crucial for Redis Cluster. **Values** such as version, status, TTL, counts, or operation IDs belong in `ARGV`.

Avoid:

~~~lua
-- Anti-pattern: constructing key names dynamically from payload args.
local targetKey = "device:" .. ARGV[1] .. ":" .. ARGV[2]
return redis.call("HGET", targetKey, "status")
~~~

This obscures key scope, breaks Cluster routing, and opens cross-namespace access risks. Key names must be built and tenant-validated by the Java adapter, then passed via `KEYS`.

### 2.3. Lua Is Not a Miniature Java Application Server

Redis scripts execute inside a sandboxed Lua runtime with restricted libraries and APIs. Never design scripts to make HTTP calls, read files, sleep arbitrarily, spawn threads, or open connections to external databases. All external business I/O belongs in the **Java/service layer**.

Common Redis versions embed a Lua 5.1-compatible runtime for scripting; check capabilities supported by your deployed Redis version instead of assuming standalone modern Lua features. Never expect Redis to auto-load external Lua libraries.

### 2.4. Lua Types and RESP Replies

A script can return:

~~~lua
return {1, 8, "APPLIED"}
~~~

Java clients receive an array containing integers/strings depending on codec and `ScriptOutputType`. Returning `nil` converts to a null reply; calling `redis.error_reply(...)` causes the client to receive a **Redis error**, not a normal success value.

Define a **fixed response contract** rather than returning a number sometimes, JSON strings other times, or inconsistent arrays:

| Code | Meaning in the CAS Script Contract Below |
| --- | --- |
| `1` | Updated; second element is the new version |
| `0` | Version or status mismatch; second element may be observed version |
| `-1` | Device key does not exist |
| `-2` | Hash exists yet lacks required fields |

This is an **application convention**, not a built-in Redis error table. Java must verify element counts, types, and reject unrecognized codes.

## 3. Practical Case 1: Compare-and-Set (CAS) on a Redis Hash Status

### 3.1. Business Preconditions

Device Hash:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE version 7 siteId site-2
~~~

Requirements:

1. Transition status only if `version=7` **and** `status=ACTIVE`.
2. On success, set `status=MAINTENANCE` and increment version to 8 inside the same script.
3. Two concurrent requests both expecting version 7 **must never both win**.
4. Never create a new Hash if the key is missing.
5. Never treat a timeout as “definitely failed”.

### 3.2. `cas_device_status.lua` Script

~~~lua
-- KEYS[1]: device Hash key
-- ARGV[1]: expectedVersion, non-negative integer string
-- ARGV[2]: expectedStatus
-- ARGV[3]: nextStatus
--
-- Returns {1, newVersion}, {0, observedVersion}, {-1, 0}, {-2, 0}

if #KEYS ~= 1 or #ARGV ~= 3 then
    return redis.error_reply("ERR invalid script arguments")
end

if ARGV[2] == "" or ARGV[3] == "" then
    return redis.error_reply("ERR missing status")
end

local keyType = redis.call("TYPE", KEYS[1]).ok
if keyType == "none" then
    return {-1, 0}
end
if keyType ~= "hash" then
    return redis.error_reply("WRONGTYPE expected hash")
end

local currentVersion = redis.call("HGET", KEYS[1], "version")
local currentStatus = redis.call("HGET", KEYS[1], "status")
if not currentVersion or not currentStatus then
    return {-2, 0}
end

-- Validate before writing to avoid HINCRBY type errors or overflow.
if not string.match(currentVersion, "^%d+$") then
    return redis.error_reply("ERR invalid stored version")
end

local numericVersion = tonumber(currentVersion)
if not numericVersion or numericVersion >= 9007199254740991 then
    return redis.error_reply("ERR version out of safe Lua range")
end

if currentVersion ~= ARGV[1] or currentStatus ~= ARGV[2] then
    return {0, numericVersion}
end

local nextVersion = redis.call("HINCRBY", KEYS[1], "version", 1)
redis.call("HSET", KEYS[1], "status", ARGV[3])
return {1, nextVersion}
~~~

Deliberate design choices:

- `TYPE` detects mismatched key types prior to writing.
- `HGET` and comparisons run **inside the script**, not in Java.
- Both `version` and `status` are verified before mutating.
- `HINCRBY` increments the integer inside Redis; `HSET` updates only one field while preserving sibling Hash fields.
- Keeping the illustrative version cap below \(2^{53}\) avoids integer precision loss since Lua numbers are double-precision floats. Redis supports 64-bit integers in several commands, yet Lua/JSON/clients have differing numeric bounds; pick realistic version bounds accordingly.

The script **does not** know whether `MAINTENANCE` is a valid domain state transition. Java must validate transitions or pass allowed states from a trusted state machine; never accept arbitrary `nextStatus` inputs and treat CAS as authorization.

### 3.3. Illustrative `EVAL` Invocation

~~~text
EVAL "<CAS script text above>" 1
     device:factory-a:pump-07
     7 ACTIVE MAINTENANCE
~~~

This illustrates **command structure**, not a shell line to copy verbatim with `<script text ...>`. In Java, we pass the full script string directly in the upcoming section.

On success:

~~~text
Reply: [1, 8]
Hash:
  status = MAINTENANCE
  version = 8
~~~

Request B concurrently passing `7 ACTIVE DISABLED`:

~~~text
Reply: [0, 8]
Hash remains:
  status = MAINTENANCE
  version = 8
~~~

**Important:** A conflict on the second request only proves the old condition no longer holds. If the first request timed out and was retried, a conflict on the retry **does not prove** the first attempt failed; the first request itself may have succeeded.

### 3.4. CAS Prevents Lost Updates, Not Missing Idempotency

Suppose Request A changes status and Redis returns `[1,8]`, yet the reply is lost. Java does not know whether the write succeeded, so an operation identifier like `op-117` is essential for critical use cases.

CAS with `expectedVersion=7` makes the retry return conflict once version became 8. Yet the exact same reply occurs if a **different request** won the race. Applications needing to know “did operation A succeed?” require a **recorded operation receipt** or reconcilable evidence rather than inspecting current version alone.

## 4. Practical Case 2: Limiting Request Counts in a Window

### 4.1. Why Separate `INCR` Followed by `EXPIRE` Has Gaps

A fixed-window rate limiter caps an actor at 100 requests per minute. A naive implementation:

~~~redis
INCR ratelimit:factory-a:user-17:bucket
EXPIRE ratelimit:factory-a:user-17:bucket 60
~~~

If the process crashes between `INCR` and `EXPIRE`, the key can **never expire**. Conversely, calling `EXPIRE 60` on every request continuously slides the window forward, breaking fixed-window semantics.

A short script can check the cap, increment, and attach TTL **only when the key is created**, with no chance of interleaving.

### 4.2. Fixed-Window Script That Does Not Increment When Rejected

~~~lua
-- KEYS[1]: rate-limit key scoped to tenant/actor/time-bucket
-- ARGV[1]: maximum requests allowed in bucket
-- ARGV[2]: TTL in milliseconds
-- Reply: {allowed(1/0), used, pttlMillis}

if #KEYS ~= 1 or #ARGV ~= 2 then
    return redis.error_reply("ERR invalid script arguments")
end

local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])

if not limit or limit < 1 or limit > 1000000
        or limit % 1 ~= 0 then
    return redis.error_reply("ERR invalid request limit")
end

if not windowMs or windowMs < 1
        or windowMs > 86400000 or windowMs % 1 ~= 0 then
    return redis.error_reply("ERR invalid window duration")
end

local raw = redis.call("GET", KEYS[1])
if raw then
    local used = tonumber(raw)
    if not used or used < 0 or used % 1 ~= 0 then
        return redis.error_reply("ERR invalid stored counter")
    end

    local ttl = redis.call("PTTL", KEYS[1])
    if ttl == -1 then
        return redis.error_reply("ERR rate-limit key has no TTL")
    end
    if used >= limit then
        return {0, used, ttl}
    end
end

local used = redis.call("INCR", KEYS[1])
if used == 1 then
    redis.call("PEXPIRE", KEYS[1], windowMs)
end

return {1, used, redis.call("PTTL", KEYS[1])}
~~~

Key example:

~~~text
ratelimit:factory-a:user-17:20261129T0900
~~~

`20261129T0900` is the minute bucket computed by a trusted server-side component—never an arbitrary client-supplied bucket string allowing rate-limit bypass. Across multiple Java instances, align clock/bucket computation and account for clock skew.

### 4.3. Sample Result Progression

Assuming `limit=3` and a fresh key:

| Request in Same Bucket | Example Reply | Decision |
| --- | --- | --- |
| 1 | `{1,1,60000}` | Allowed |
| 2 | `{1,2,53000}` | Allowed |
| 3 | `{1,3,42000}` | Allowed |
| 4 | `{0,3,37000}` | Rejected, count unchanged |
| 5 | `{0,3,31000}` | Still rejected |

`pttlMillis` varies dynamically with execution timing, so numbers are illustrative. When the next bucket starts, Java uses the **new bucket key** and counting resets.

**Fixed windows** exhibit boundary bursts: a user can send 3 requests at the end of one minute and 3 at the start of the next in a very short interval. When strict per-second sliding limits or smooth token replenishment are needed, evaluate tested sliding-window or token-bucket implementations with explicit element and complexity bounds.

### 4.4. Design Limitations of This Rate Limiter Script

- Avoid a single global key for millions of users when partitioning by actor/tenant works.
- `GET` values must be integer Strings; wrong-type keys fail the script rather than letting it delete another feature's keys.
- If an existing key lacks a TTL, the script explicitly rejects it and flags schema corruption.
- `INCR`/`PEXPIRE` do not magically roll back on runtime errors or Redis OOM.
- `maxmemory` eviction policies can evict keys **before expiry**, allowing extra requests through.
- Redis replica lag or failover can alter enforced limits depending on deployment setup.
- When rate limiting is a hard security or billing boundary, evaluate durability, fail-closed policies, and failure modes—do not merely benchmark happy paths.

## 5. `redis.call`, `redis.pcall`, and the Truth About Rollback

### 5.1. Distinguishing Controlled Errors from Runtime Errors

~~~lua
local reply = redis.pcall("HINCRBY", KEYS[1], "counter", 1)
if type(reply) == "table" and reply.err then
    return redis.error_reply("ERR invalid counter field")
end
return reply
~~~

`redis.pcall` lets Lua catch a Redis **error reply**. However, it **does not** make commands undoable or turn a script into a rollback-capable transaction.

Dangerous example:

~~~lua
redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "status", "DONE")
return 1
~~~

If `KEYS[2]` holds a String instead of a Hash, `HSET` fails with `WRONGTYPE`. **The preceding `INCR` already executed and is not reverted.** Java receives an exception while state has partially mutated.

### 5.2. The *Validate Before Mutate* Principle

Before the first write command:

1. Validate `KEYS` count, `ARGV` count, formats, and allowed numeric ranges.
2. Validate required key existence, Redis key types, and versions/schemas.
3. Validate every business precondition determinable prior to writing.
4. Only then perform short, predictable write commands.

Preflight example:

~~~lua
local aType = redis.call("TYPE", KEYS[1]).ok
local bType = redis.call("TYPE", KEYS[2]).ok

if aType ~= "hash" then
    return redis.error_reply("ERR source must be a hash")
end
if bType ~= "set" and bType ~= "none" then
    return redis.error_reply("ERR index must be a set")
end

-- Check version/status before beginning writes.
~~~

**Validate-before-mutate reduces errors**, yet does not create absolute rollback: OOM, write errors, bugs later in the script, or other faults can still occur. For strict invariants, prefer **a single built-in Redis command** when sufficient, or design reconcilable/repairable mutations on storage matching durability needs.

### 5.3. Never Catch All Errors and Return “Success”

~~~lua
-- Anti-pattern: masking failures with a success code.
local r = redis.pcall("HINCRBY", KEYS[1], "version", 1)
if type(r) == "table" and r.err then
    return 1
end
return 1
~~~

Java would never know the operation failed. When translating `redis.pcall` errors into application outcomes, return **explicit failure codes**, log safely, and avoid misleading callers.

## 6. Resource Limits: A Slow Script Can Stall Redis

### 6.1. Atomic Execution Means Zero Interleaving

While a script executes, Redis cannot interleave other commands between the script's Redis commands. Consequently, a slow script spikes latency for **every client hitting that Redis execution thread/instance**, not just the caller invoking the script.

~~~text
Client A sends script taking 1,500 ms
            |------------------------------------|
Client B tiny GET       waiting ...
Client C tiny INCR         waiting ...
Client D PING                        waiting ...
~~~

Never use Lua to process a million documents, run heavy computations, or scan entire keyspaces. Keep inside Lua **only the minimal atomic step**, leaving heavy processing to Java, workers, or specialized engines.

### 6.2. `lua-time-limit` Is Not an Auto-Abort Rollback Timer

Redis provides `lua-time-limit` (commonly defaulting around **5,000 ms** in typical versions/configs). Once a script exceeds this threshold, Redis flags *slow/busy script* state and adjusts request/admin command handling.

**Do not assume the script auto-kills after 5 seconds with everything rolled back.** Runaway Lua scripts can continue occupying the event loop. Exact behavior and detection depend on Redis version and deployment.

During an incident, `SCRIPT KILL` can only abort a script **that has not executed any write commands** under Redis safety rules. Once a script has mutated data, Redis cannot arbitrarily kill it while preserving atomic execution guarantees. Emergency measures like shutting down the server unsaved are severe operational incidents, **not an application timeout or retry mechanism**.

### 6.3. Separating Resource Budgets

| Budget | Belongs To | What Must Be Understood |
| --- | --- | --- |
| Client request deadline | Java HTTP/API | Expiring deadline does not halt an already-running Redis script |
| Lettuce command timeout | Driver | Client timeout does not prove the script never wrote |
| `lua-time-limit` | Redis server | Administrative busy-script threshold, not a rollback timer |
| Command count inside script | Algorithm design | More commands extend blocking duration |
| Key/collection size | Redis data model | `SMEMBERS`/`HGETALL` can cost O(N) |
| `KEYS`/`ARGV` and reply payload | Client/server/network | Oversized data strains allocation/serialization/transport |
| Memory / maxmemory | Redis instance | OOM/eviction can reject writes or drop data per policy |
| Cluster hash slots | Redis Cluster | Multi-key scripts must obey slot locality/routing |

### 6.4. Avoid Unbounded Scans Inside Scripts

Dangerous patterns:

~~~lua
-- Anti-pattern 1: loading a huge Set entirely into Lua.
local ids = redis.call("SMEMBERS", KEYS[1])
for _, id in ipairs(ids) do
    -- Per-ID work scaling with total Set size.
end
~~~

~~~lua
-- Anti-pattern 2: scanning the entire keyspace, blocking severely.
local keys = redis.call("KEYS", "device:*")
return #keys
~~~

~~~lua
-- Anti-pattern 3: unbounded loop driven by caller input.
local n = tonumber(ARGV[1])
for i = 1, n do
    redis.call("INCR", KEYS[1])
end
~~~

Replace with:

- Single atomic `INCRBY key n` instead of looping `INCR` `n` times.
- `SISMEMBER` instead of `SMEMBERS` + Lua scan when checking a single ID.
- Java-side bounded batching issuing small separate commands when traversal is required.
- Cursor-based `SCAN`/`SSCAN`/`HSCAN` in **workers**, never packing full keyspace scans inside an atomic script.
- Secondary indexes/materialized views or a proper query engine for multi-field filtering.

**Even `SCAN` does not offer a consistent snapshot** over changing data; it simply avoids locking the keyspace in one shot.

### 6.5. Algorithmic Bounds Must Be Validated Before Execution

A healthy script should be **O(1)** or bounded to a small constant number of keys/fields. If O(log N) is unavoidable—such as updating a Sorted Set via `ZADD`—bound N and watch hot keys. Never allow `for i=1,ARGV[1]` where callers could pass `999999999`.

Validation example:

~~~lua
local count = tonumber(ARGV[1])
if not count or count < 1 or count > 100
        or count % 1 ~= 0 then
    return redis.error_reply("ERR count out of range")
end
~~~

Java must also **cap key counts per `EVAL`**, total input bytes, reply sizes, concurrency, and deadlines. Java-side checks do not replace script-side validation when multiple clients can access Redis.

### 6.6. Scripts Must Not Return Huge Payloads

~~~lua
-- Anti-pattern: returning an entire potentially huge Hash.
return redis.call("HGETALL", KEYS[1])
~~~

If the API only needs `{status,version}`, use:

~~~lua
return redis.call("HMGET", KEYS[1], "status", "version")
~~~

Response size impacts memory, codecs, and network latency regardless of how fast Redis runs. Keep outputs compact with versioned response structures.

## 7. Multi-Key Scripts and Redis Cluster

### 7.1. Single Redis Instance vs Multi-Slot Cluster

On single-instance Redis, a script can access multiple keys on that instance:

~~~text
KEYS[1] = device:factory-a:pump-07
KEYS[2] = devices:factory-a:status:ACTIVE
KEYS[3] = devices:factory-a:status:MAINTENANCE
~~~

In **Redis Cluster**, multi-key scripts must satisfy **same hash slot** constraints per Cluster capability and command rules. You cannot use Lua to create a transaction spanning two shards in different slots.

Hash tag example:

~~~text
device:{factory-a}:pump-07
devices:{factory-a}:status:ACTIVE
devices:{factory-a}:status:MAINTENANCE
~~~

All three keys share `{factory-a}`, so Redis Cluster hashes the tag and maps them to one slot. However, **packing every key of a large tenant into one slot** creates a hot slot bottleneck. Never assign a single system-wide hash tag just so scripts can touch multiple keys.

### 7.2. Script Maintaining a Hash and Secondary Index

Scenario: change device status and move its ID between two status index Sets.

~~~lua
-- KEYS[1] = device Hash
-- KEYS[2] = old status Set
-- KEYS[3] = new status Set
-- ARGV[1] = expectedVersion
-- ARGV[2] = expectedStatus
-- ARGV[3] = nextStatus
-- ARGV[4] = deviceId

if #KEYS ~= 3 or #ARGV ~= 4 then
    return redis.error_reply("ERR invalid arguments")
end

local t1 = redis.call("TYPE", KEYS[1]).ok
local t2 = redis.call("TYPE", KEYS[2]).ok
local t3 = redis.call("TYPE", KEYS[3]).ok

if t1 ~= "hash" then
    return redis.error_reply("ERR missing or invalid device hash")
end
if (t2 ~= "set" and t2 ~= "none")
        or (t3 ~= "set" and t3 ~= "none") then
    return redis.error_reply("ERR invalid index set type")
end

local v = redis.call("HGET", KEYS[1], "version")
local s = redis.call("HGET", KEYS[1], "status")
if not v or not s then
    return {-2, 0}
end

if not string.match(v, "^%d+$") then
    return redis.error_reply("ERR invalid version")
end
local version = tonumber(v)
if not version or version >= 9007199254740991 then
    return redis.error_reply("ERR version out of range")
end

if v ~= ARGV[1] or s ~= ARGV[2] then
    return {0, version}
end

local newVersion = redis.call(
        "HINCRBY", KEYS[1], "version", 1)
redis.call("HSET", KEYS[1], "status", ARGV[3])
redis.call("SREM", KEYS[2], ARGV[4])
redis.call("SADD", KEYS[3], ARGV[4])
return {1, newVersion}
~~~

This is an **educational example**, appropriate when schemas and same-slot placement are controlled. Its limitations:

- Java must validate `tenantId`, `deviceId`, status transitions, and key names—never let clients inject arbitrary raw keys.
- If the Hash holds `version` yet the index Sets previously drifted out of sync, this script does not automatically heal all stale index entries.
- If Redis hits OOM or a write command errors after an earlier write ran, **no full rollback occurs**; metrics and reconciliation are required.
- If old and new status match, consider returning a no-op or distinct condition rather than bumping version and removing/re-adding to the same Set.
- Does not guarantee synchronization to MongoDB/Cassandra/Neo4j or all Redis replicas.

### 7.3. When Must the Architecture Change?

If every device of a major tenant had to be forced into one slot solely to update indexes atomically, that design will not scale well. Consider:

1. An authoritative source (e.g. MongoDB) guards state via version/CAS.
2. Emit events carrying `entityId`, `generation`, `version`, and `operationId` via outbox/CDC.
3. Consumers update Redis Hashes/Sets/ZSets idempotently and in version order.
4. Monitor projection lag; rebuild/reconcile on missing or out-of-order events.
5. Critical read paths never rely on stale caches for business decisions.

In return, Redis projections **can lag behind the source**. This is an explicit trade-off between local atomicity, shard load distribution, and system-wide consistency.

## 8. `EVALSHA`, Script Cache, and Redis Functions

### 8.1. Why Avoid Sending Full Script Source on Every Request?

`EVAL` transmits full Lua source on each invocation. For static, frequently invoked scripts, Redis allows caching the script and calling it by **SHA1 digest**:

~~~text
SCRIPT LOAD "<Lua source>"
=> SHA1 digest

EVALSHA <sha1> 1 device:factory-a:pump-07 7 ACTIVE MAINTENANCE
~~~

This is the conceptual flow. SHA1 here acts strictly as a **cache identifier**, not a security signature authenticating callers or encrypting code.

### 8.2. `NOSCRIPT` Must Have a Recovery Path

The script cache may not hold a script—e.g. after restarts/failovers, `SCRIPT FLUSH`, version-specific cache eviction, or routing to a different node. Then `EVALSHA` returns `NOSCRIPT`.

Strategy:

~~~text
Load script at startup/warm-up on appropriate endpoints.

On call:
  EVALSHA(sha, keys, args)
  if NOSCRIPT -> EVAL(originalScript, keys, args)
  if other error -> classify by operation and evidence.
~~~

Subtle distinction: `NOSCRIPT` confirms the target node **does not have that script SHA cached**, making fallback to `EVAL` safe for **that specific call**. Conversely, a **timeout or connection reset after sending `EVALSHA`** is not `NOSCRIPT`; blindly falling back/retrying can execute the operation twice.

For stateful scripts, maintain versioned script IDs, backward-compatibility tests, and manage static sources alongside Java code. Script SHAs do not replace schema migrations.

### 8.3. Script Caching and Versioned Rollouts

In newer Redis versions, scripts loaded via `EVAL`/`EVAL_RO` may have different caching lifecycles from explicitly `SCRIPT LOAD`ed scripts; never assume a script persists permanently across deployments/failovers.

In multi-instance Java deployments, every instance must handle cache misses when hitting different Redis nodes. Never load a script once from a single Java instance expecting every shard/replica to retain it forever.

### 8.4. Redis Functions

Redis supports **Functions** in compatible versions, letting you manage server-side function libraries invoked via `FCALL`/`FCALL_RO` through a dedicated interface. Functions have different lifecycles, deployment models, replication/persistence, and ACL permissions compared to the `EVALSHA` script cache.

| Mechanism | Best Fit When | Things to Note |
| --- | --- | --- |
| `EVAL` | Short scripts, demos, cache-miss fallback | Transmits source on every call |
| `SCRIPT LOAD` + `EVALSHA` | High-frequency static scripts | Handle `NOSCRIPT`, versioning/deployment |
| Redis Functions | Server-side operations managed as a versioned library | Library deployment, versioning, permissions, and compatibility |
| `MULTI/EXEC` | Pre-known command sequences without complex server conditionals | No full rollback on runtime error; pair with `WATCH` for OCC |
| `WATCH` + `MULTI/EXEC` | Key-level OCC where logic prepares values client-side | Round trips and conflict retries |

Do not switch to Functions simply to write bigger server-side code: CPU budgets, key slots, correctness, monitoring, and retry rules still apply.

### 8.5. Read-Only Scripts

When a script is **read-only**, Redis versions supporting `EVAL_RO`/`EVALSHA_RO` allow declaring read-only intent. This assists routing/ACLs and prevents accidentally sending mutating scripts to read-only endpoints.

Still, a read-only script hitting a **lagging replica** can return stale data. “Read-only” differs from “reads latest state”, and read-only flags do not give replicas strong consistency.

## 9. Java Lettuce: Executing CAS and Decoding Replies

### 9.1. Use Static Scripts; Never Concatenate Lua from Input

Java 17 example using Lettuce's Sync API; in production classes, keep the full CAS source from Section 3 in a string constant or packaged resource. Here the script is slightly condensed while retaining **core logic**:

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

record CasApplied(long newVersion) implements CasOutcome {}
record CasConflict(long observedVersion) implements CasOutcome {}
record CasMissing() implements CasOutcome {}
record CasMalformed() implements CasOutcome {}

sealed interface CasOutcome
        permits CasApplied, CasConflict, CasMissing, CasMalformed {}

final class DeviceCasWriter {
    private static final String SCRIPT = """
        local t = redis.call('TYPE', KEYS[1]).ok
        if t == 'none' then return {-1, 0} end
        if t ~= 'hash' then
            return redis.error_reply('WRONGTYPE expected hash')
        end
        local v = redis.call('HGET', KEYS[1], 'version')
        local s = redis.call('HGET', KEYS[1], 'status')
        if not v or not s then return {-2, 0} end
        if not string.match(v, '^%d+$') then
            return redis.error_reply('ERR invalid version')
        end
        local n = tonumber(v)
        if not n or n >= 9007199254740991 then
            return redis.error_reply('ERR version too large')
        end
        if v ~= ARGV[1] or s ~= ARGV[2] then
            return {0, n}
        end
        local next = redis.call('HINCRBY', KEYS[1], 'version', 1)
        redis.call('HSET', KEYS[1], 'status', ARGV[3])
        return {1, next}
        """;

    private final RedisCommands<String, String> redis;

    DeviceCasWriter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    CasOutcome changeStatus(
            String key,
            long expectedVersion,
            String expectedStatus,
            String nextStatus) {

        if (expectedVersion < 0
                || expectedVersion >= 9007199254740991L) {
            throw new IllegalArgumentException("Invalid version");
        }

        List<Object> raw = redis.eval(
                SCRIPT,
                ScriptOutputType.MULTI,
                new String[] {key},
                Long.toString(expectedVersion),
                expectedStatus,
                nextStatus);

        if (raw == null || raw.size() != 2) {
            throw new IllegalStateException(
                    "Invalid Redis script reply");
        }

        int code = ((Number) raw.get(0)).intValue();
        long value = ((Number) raw.get(1)).longValue();

        return switch (code) {
            case 1 -> new CasApplied(value);
            case 0 -> new CasConflict(value);
            case -1 -> new CasMissing();
            case -2 -> new CasMalformed();
            default -> throw new IllegalStateException(
                    "Unknown Redis script reply code");
        };
    }
}
~~~

Assumptions:

- The key was constructed by the application using authenticated `tenantId` and `deviceId`.
- `expectedStatus`/`nextStatus` were validated against the domain state machine.
- Redis data types and `version` field schema are stable.
- The code uses `ScriptOutputType.MULTI` matching the two-integer Lua array; driver/codec versions can vary Java element types, so integration tests must verify actual mapping.
- `CasMissing` means the key is absent in that Redis instance; if Redis is only a cache, **never infer the authoritative entity does not exist**.

This sample calls `EVAL` for clarity. When optimizing with `EVALSHA`, handle `NOSCRIPT` specifically as shown in Section 8; never catch every `RedisCommandExecutionException` and blindly rerun `EVAL`.

### 9.2. Proper Client and Connection Management

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisScriptBootstrap {
    static void runOncePerApplicationLifecycle(
            String redisUri) {
        RedisClient client = RedisClient.create(redisUri);
        try (StatefulRedisConnection<String, String> connection =
                client.connect()) {
            DeviceCasWriter writer =
                    new DeviceCasWriter(connection.sync());

            CasOutcome outcome = writer.changeStatus(
                    "device:factory-a:pump-07",
                    7, "ACTIVE", "MAINTENANCE");

            System.out.println(outcome);
        } finally {
            client.shutdown();
        }
    }
}
~~~

This is a **one-shot demo**, not a recommendation to create a `RedisClient` per HTTP request. In Spring or server apps, tie client/connection lifetimes to the application lifecycle and explicitly configure:

- TLS/ACLs and secrets from secure configuration.
- Standalone/Sentinel/Cluster mode matching real topology.
- Client command timeouts and overall request deadlines.
- Concurrent request limits, event-loop health, and connection usage.
- Metrics, tracing, and controlled retry policies.

Blocking commands like `BLPOP` should not share connections in ways that stall short commands; likewise, Lua scripts must remain short because they **block the Redis server**, not merely a Java thread.

### 9.3. When `EVAL` Throws an Exception

Distinguish these outcome categories:

~~~text
EVAL reply {1,newVersion}     -> APPLIED
EVAL reply {0,currentVersion} -> CONFLICT
EVAL reply {-1,0}             -> KEY_MISSING
EVAL error WRONGTYPE          -> SCHEMA/KEY_TYPE_ERROR
EVAL error OOM/runtime        -> Partial writes may exist if earlier writes ran
EVAL timeout after send       -> WRITE_OUTCOME_UNKNOWN
EVAL on invalid slot          -> CONFIGURATION/ROUTING_ERROR
~~~

**Never** convert every `EVAL` error into `false` or `Optional.empty()`. A runtime exception after a script already mutated data may demand **reconciliation**, not “condition not met”.

## 10. Spring Data Redis: Using `RedisScript` Instead of Raw Commands

### 10.1. `DefaultRedisScript` Inside an Adapter

Spring Data Redis executes Lua scripts through `RedisTemplate`/`StringRedisTemplate`:

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class SpringDeviceCasAdapter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<List> script;

    SpringDeviceCasAdapter(
            StringRedisTemplate redis,
            String luaSource) {
        this.redis = Objects.requireNonNull(redis);
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(luaSource);
        this.script.setResultType(List.class);
    }

    @SuppressWarnings("unchecked")
    List<?> executeRaw(
            String scopedDeviceKey,
            long expectedVersion,
            String expectedStatus,
            String nextStatus) {
        List<?> reply = redis.execute(
                script,
                List.of(scopedDeviceKey),
                Long.toString(expectedVersion),
                expectedStatus,
                nextStatus);

        if (reply == null || reply.size() != 2) {
            throw new IllegalStateException(
                    "Invalid or missing script response");
        }
        return reply;
    }
}
~~~

`luaSource` must be an **application-controlled static resource**, never Lua passed in via HTTP requests. Map `{code,version}` to `CasOutcome` as shown in the Lettuce section; never leak raw `List<?>` into controllers.

`StringRedisTemplate` uses String serializers for keys and arguments. When using `RedisTemplate<K,V>` with other serializers, byte representations of keys/ARGV may differ from what Lua expects. **Serializers are part of your Redis access schema** and require integration testing.

### 10.2. Notes on `RedisScriptExecutor`

Spring Data Redis typically uses SHA caching with fallback to script source under the hood, yet applications **must still classify errors** rather than wrapping every exception in a retry loop. When upgrading Spring Data/drivers or moving to Redis Cluster, verify execution paths, reply mapping, and routing in realistic environments.

Inside pipelines or transactions, Spring Redis operations may return placeholder/null values at queue time; never assume a script call inside those contexts returns `List` immediately like a standalone synchronous call.

### 10.3. Lua Does Not Replace Domain Repository Abstractions

Applications should never execute:

~~~java
redisTemplate.execute(arbitraryScriptFromRequest, keys, args);
~~~

Instead, define a domain port:

~~~java
interface DeviceStatusPort {
    CasOutcome changeIfUnmodified(
            String tenantId,
            String deviceId,
            long expectedVersion,
            String expectedStatus,
            String nextStatus);
}
~~~

The adapter handles:

- Key namespace formatting, versioning, and codecs.
- Invoking versioned Lua scripts.
- Mapping replies and exceptions.
- Enforcing payload limits and deadlines.
- Recording metrics/traces without exposing sensitive keys.

The use case handles authorization, state machines, and business idempotency.

## 11. Retries, Idempotency, and Indeterminate Outcomes

### 11.1. Client Timeouts Do Not Stop an Already-Started Script

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis
    J->>R: EVAL CAS(expected=7, op-117)
    R->>R: version=8, status=MAINTENANCE
    R--xJ: Response lost
    Note over J: Timeout; unknown whether applied
    J->>R: Retry EVAL CAS(expected=7)
    R-->>J: Conflict, observed version=8
    Note over J: Conflict does not prove first attempt failed
~~~

With rate-limiter scripts, retrying after timeout can **increment the quota a second time**, prematurely rejecting users. With `LPOP` scripts, retrying pops **a different job**. There is no universal retry rule for every script.

### 11.2. Three Operation Categories

| Operation Category | Examples | Retry After Timeout |
| --- | --- | --- |
| Read-only | Multi-field `HMGET` script | Bounded retries allowed within deadline if staleness is acceptable |
| Idempotent for fixed args & state | `SET` deterministic value under matching conditions | Retryable under verified version/TTL rules |
| Non-idempotent | `INCRBY`, `ZINCRBY`, job pop, resource allocation | **Never** retry blindly; needs operation ID, dedup, reconciliation |
| Conditional CAS | Transition status/version on matching `expectedVersion` | Retry may return conflict; must verify which operation won |

Never confuse “the same Lua script” with “the same business operation”. One script validly runs for many distinct operation IDs, whereas the same operation ID must not apply twice when business contracts require an exactly-once effect.

### 11.3. Operation IDs and Receipts

One approach for sensitive operations is generating a stable `operationId` and persisting a receipt:

~~~text
operationId: reserve-factory-a-pump-07-req-117
payloadFingerprint: canonical hash of (tenant,device,action,quantity)
outcome: APPLIED/REJECTED
resourceVersion: 8
~~~

When a request arrives with the same ID:

1. Check the receipt in an authoritative store.
2. If fingerprint matches and already completed, return the prior outcome.
3. If same ID arrives with a different payload, reject.
4. If receipt status is unclear, reconcile via version/state and operation logs.
5. If a receipt expired or was evicted, never blindly assume the operation never ran if duplicates are forbidden.

Short-TTL Redis keys can suffice for rate-limit dedup or transient tasks; for payments, inventory ledgers, or high-durability transactions, maintain an **authoritative store and retention policy** rather than trusting evictable cache keys as permanent proof.

### 11.4. Partial Mutation Failures

Scripts **lack automatic rollback** when a later command errors. If a script updates two keys and the second command fails, the client sees an error while the first key remains modified.

Mitigations:

- Minimize write commands and pre-validate all checkable preconditions.
- Record event/operation receipts sufficient for version-based **reconciliation**.
- Configure memory, ACLs, key types, and schemas carefully.
- Build reconciliation jobs to heal drifted secondary indexes.
- For multi-entity invariants unable to tolerate partial effects, choose a backend/transaction model suited to them rather than expecting Lua to roll back.

## 12. Security and Script Permission Boundaries

### 12.1. Never Accept Lua Source from External Callers

Redis Lua executes with all key/command permissions granted to the calling connection's ACL. Letting users pass raw Lua through APIs opens unauthorized reads/writes, CPU exhaustion, and cross-key tampering.

Principles:

- Scripts must be **reviewed, version-controlled, and packaged** with the application.
- Callers pass only **validated business parameters**, never arbitrary Redis commands or Lua expressions.
- `KEYS` are constructed from trusted server-side namespaces and tenants.
- Enforce least-privilege Redis ACLs, TLS, and secrets management.
- Audit/meter script invocations by operation name; never log raw secret tokens or sensitive payloads.
- Cap `ARGV` sizes, key counts, concurrency, and script reply sizes.

### 12.2. Tenant Scoping Must Live in Key Construction

~~~java
static String keyForDevice(String tenantId, String deviceId) {
    if (!tenantId.matches("[a-z0-9-]{1,40}")
            || !deviceId.matches("[a-zA-Z0-9-]{1,80}")) {
        throw new IllegalArgumentException("Invalid identifier");
    }
    return "device:" + tenantId + ":" + deviceId;
}
~~~

This illustrates **syntactic validation only**; in production, derive `tenantId` from the security context rather than a client-spoofable payload field. If IDs allow Unicode or delimiters, apply collision-free encoding/escaping.

When using Cluster hash tags, never interpolate `{...}` from unvalidated inputs lest callers redirect keys into unintended slots.

### 12.3. Lua Scripts Cannot Bypass Authorization

A CAS script checks only version and status; it cannot verify whether the caller is authorized to change `ACTIVE` to `DISABLED` unless the application already validated permissions and/or checks authoritative state.

Never pass `userId` in `ARGV` and blindly trust it: clients can forge unauthenticated inputs. For security-critical actions, base authorization on fresh authoritative data, not a lagging Redis cache.

## 13. Monitoring Performance and Handling Slow Scripts

### 13.1. Measure Both Script and Backend

Measuring only `EVAL` duration in Java misses time spent waiting on connection pools or network hops. Observe multiple signals:

| Metric | Purpose |
| --- | --- |
| Client script duration p50/p95/p99 | End-user API latency |
| Redis `SLOWLOG` | Which commands run slowly server-side |
| Redis `LATENCY`/monitoring | Detects event-loop stalls |
| Client command timeout count | Requests missing replies before deadline |
| Redis CPU and memory | Catches CPU-bound scripts or OOM |
| Command throughput by script | Load distribution |
| `NOSCRIPT` count | Script cache misses across deploys/failovers |
| Business conflict count | CAS contention vs server errors |
| Unknown write outcome count | Reconciliation demand after timeouts |
| Replica lag / Cluster slot load | Stale reads and hot slots |

Avoid high-cardinality metric labels like raw `deviceId`, tenant ID, Redis key, or script payloads. Label by `scriptName`, `scriptVersion`, `operationType`, `outcomeKind`, and backend/cluster group.

### 13.2. Controlled Diagnostic Commands

~~~redis
SLOWLOG GET 10
INFO commandstats
INFO memory
INFO replication
~~~

These commands expose observability subject to Redis versions and ACL permissions. Never run `MONITOR` continuously in production to debug scripts: it adds heavy overhead and exposes command arguments. Use telemetry and sampling compliant with data policies.

### 13.3. When a Script Reports Busy

Operational runbook:

1. Identify the offending script/version and caller workload via telemetry.
2. Determine whether the script is **read-only** or has mutated data; never kill blindly.
3. Follow Redis operational runbooks to restore service while accounting for data loss and replication.
4. Post-recovery, **reconcile any indeterminate write outcomes**.
5. Fix the root cause: O(N) algorithms, uncapped inputs, hot keys, `HGETALL`/`SMEMBERS`, missing bounds.
6. Update SLOs, stress tests, and Java circuit breakers.

Key point: raising client timeouts never fixes an infinite-loop script; it only keeps clients hanging longer while Redis remains stalled.

## 14. Testing Lua Scripts Against Real Redis

### 14.1. Minimum Behavioral Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| CAS matching version + status | Replies applied; version increments by 1; new status set |
| Two clients with same `expectedVersion` | Exactly one operation applies |
| CAS stale version | Conflict, no overwrite |
| Missing Hash | Missing, does not create a new Hash |
| Hash lacking version/status | Malformed, unchanged |
| Existing key with wrong Redis type | Explicit error; not masked as conflict |
| Version too large/malformed | Errors prior to writing |
| Rate limit under cap | Allowed, counter increments, TTL attached |
| Rate limit over cap | Rejected, counter does not increment |
| New time bucket | Quota resets per policy |
| Rate-limit key wrong type / missing TTL | Schema error, does not auto-delete |
| Two keys in different Cluster slots | Rejects cross-slot transaction |
| `NOSCRIPT` after flush/failover test | Controlled load/fallback |
| Client timeout after `EVAL` executed | Unknown outcome, no blind retry |
| Script errors after a write command | Confirms **no automatic rollback** |
| Script calling `SMEMBERS` on large Set | Benchmarked/guarded strictly in isolated tests |
| Lua CAS targeting another tenant's `KEYS` | Blocked at authorization/key construction |

### 14.2. Integration Tests Need Real Redis

Unit tests mocking `redis.eval(...)` verify reply mappers like `[1,8] -> Applied(8)`, yet **prove nothing** about script atomicity, key type checks, TTLs, Redis Cluster routing, error-after-write, or server blocking.

Run tests against an isolated Redis instance/container:

1. Scope keys to a unique namespace per test run.
2. Load the real script and invoke via the real Java client.
3. Assert **final Redis state**, not solely return codes.
4. Test two concurrent connections racing CAS on version 7.
5. Test `EVALSHA` both warm and cold (`NOSCRIPT`).
6. Test TTL and expiration with realistic timing buffers.
7. If production uses Redis Cluster, add same-slot and cross-slot tests on matching topology.
8. Clean up only test keys; never call `FLUSHALL`/`FLUSHDB` on shared Redis.

### 14.3. Concurrent JUnit Contract Test Sketch

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

interface DeviceCasFixture {
    void seed(String key, String status, long version);
    CasOutcome change(
            String key, long expectedVersion,
            String expectedStatus, String nextStatus);
    long currentVersion(String key);
    void cleanupOwnKeys();
}

abstract class RedisCasContractTest {
    protected abstract DeviceCasFixture fixture();

    @Test
    void exactlyOneOfTwoConcurrentWritersWins() throws Exception {
        DeviceCasFixture redis = fixture();
        String key = "test:redis-cas:device-117";
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger wins = new AtomicInteger();

        try {
            redis.seed(key, "ACTIVE", 7L);
            Callable<Void> changeToMaintenance = () -> {
                ready.countDown();
                start.await();
                if (redis.change(key, 7L, "ACTIVE", "MAINTENANCE")
                        instanceof CasApplied) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Callable<Void> changeToDisabled = () -> {
                ready.countDown();
                start.await();
                if (redis.change(key, 7L, "ACTIVE", "DISABLED")
                        instanceof CasApplied) {
                    wins.incrementAndGet();
                }
                return null;
            };

            Future<Void> a = pool.submit(changeToMaintenance);
            Future<Void> b = pool.submit(changeToDisabled);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            a.get(10, TimeUnit.SECONDS);
            b.get(10, TimeUnit.SECONDS);
            assertEquals(1, wins.get());
            assertEquals(8L, redis.currentVersion(key));
        } finally {
            start.countDown();
            pool.shutdownNow();
            redis.cleanupOwnKeys();
        }
    }
}
~~~

This is an **abstract integration contract test**: subclasses supply a real Redis fixture and connections. It exercises two competing writes on the same version rather than simulating stale Java reads, because the script evaluates conditions **directly inside Redis**.

### 14.4. Safe Performance Testing

Never deploy an infinite-loop script to production to “test `lua-time-limit`”. In an isolated test environment, measure:

- Single-key CAS scripts under heavy contention.
- Multi-key scripts with **bounded** key counts.
- p95/p99 latency and throughput across concurrency levels.
- Impact on tiny concurrent `PING`/`GET` commands alongside a bounded slow script.
- Memory growth as payloads and collections expand.

Keep scripts within a **tight execution budget** aligned with Redis SLOs. No fixed millisecond target fits all systems; it depends on key sizes, CPU, topology, traffic volume, and latency budgets.

## 15. End-to-End Scenario: Updating Devices and Alert Indexes Together

A Java app manages 100,000 devices:

- MongoDB holds authoritative profiles and versions.
- Redis Hashes store near-real-time device status.
- Redis Sets track IDs of alerting devices.
- Redis Sorted Sets store `lastHeartbeatAt` in epoch milliseconds.
- Cassandra stores long-term telemetry.
- Neo4j stores device–zone–technician relationships.

Requirements:

1. When transitioning a device from `ACTIVE` to `MAINTENANCE`, two Java instances must not overwrite state from an old version.
2. Alert Sets must update consistently if maintained alongside the Hash.
3. Scripts must bound key counts, CPU, and memory.
4. Timeouts must never cause duplicate version bumps or double command execution.
5. MongoDB and Redis may update asynchronously; critical control commands must never rely on stale caches.

### 15.1. Choosing Mechanisms

| Need | Mechanism |
| --- | --- |
| Transition one status if version matches | Single-Hash Lua CAS or appropriate native conditional design |
| Update Hash and Set membership in same slot | Multi-key Lua with prevalidation, or WATCH/MULTI |
| Increment single-key counter | Direct `INCRBY`/`HINCRBY`, no Lua needed |
| Rate limit attaching TTL on key creation | Short bounded fixed-window Lua, or verified equivalent |
| Save authoritative state to MongoDB then update Redis | Source CAS + outbox/event consumers, accepting projection lag |
| Sync MongoDB/Cassandra/Neo4j in one transaction | Impossible via Redis Lua; requires alternative transaction/workflow design |
| Process jobs with ACK/pending/recovery | Consider Redis Streams or dedicated broker instead of raw List pops |

### 15.2. Flow When MongoDB Is Authoritative

~~~mermaid
flowchart LR
    J[Java application] --> M[(MongoDB source)]
    M --> O[Outbox / change events]
    O --> C[Version-aware consumer]
    C --> H[(Redis Hash)]
    C --> S[(Redis Set)]
    C --> Z[(Redis ZSet)]
    O --> D[(Cassandra telemetry)]
    O --> N[(Neo4j graph)]
~~~

When MongoDB enforces domain invariants, using Redis Lua to update projections **does not make Redis the source of truth**. Consumers need `entityId`, `tenantId`, version/generation, and idempotency to reject out-of-order stale events. If `DeviceDeleted(v12)` arrives before `DeviceUpdated(v11)`, tombstones/versions or rebuilds must prevent resurrecting deleted devices.

### 15.3. Review Questions

1. Why does `HGET version` in Java followed by `HSET status` suffer lost updates even though each Redis command is atomic?
2. A CAS script returns conflict after the caller timed out on an earlier attempt: does that prove the first attempt failed?
3. A script runs `INCR counter` then `HSET hash`, hitting `WRONGTYPE` on the second command: is `counter` rolled back?
4. Why is `lua-time-limit=5000` not a guarantee that scripts cleanly abort at 5 seconds?
5. Why must Lua scripts receive all key names through `KEYS`, especially under Redis Cluster?
6. What does hash tag `{factory-a}` accomplish and what risk does it pose for large tenants?
7. Why should rate-limiter keys have TTLs and account for eviction?
8. What is the difference between a `NOSCRIPT` error and a timeout after sending `EVALSHA`?
9. Can a Lua script call MongoDB to update records inside the same transaction?
10. Why is calling `SMEMBERS` inside a script far riskier than `SISMEMBER`?
11. When should you use Redis Functions over `EVALSHA`, and do resource limits fundamentally change?
12. Are unit tests mocking `[1,8]` sufficient to prove CAS atomicity?

### 15.4. Suggested Answers

- **Q1:** Two requests can concurrently read the stale version and both overwrite; a script checks and updates inside Redis in one non-interleaved execution.
- **Q2:** No. The earlier timed-out request itself may have applied. Operation IDs/receipts or source reconciliation are required.
- **Q3:** Not automatically. Scripts do not roll back earlier writes when a subsequent command hits a runtime error.
- **Q4:** It is a server busy-script monitoring threshold, not an automatic safe rollback-and-kill timer for all cases.
- **Q5:** To declare key scope for Cluster routing and forbid arbitrary dynamic key access outside contracts.
- **Q6:** Co-locates keys in one slot for multi-key operations; the trade-off is creating a hot slot limiting horizontal scaling.
- **Q7:** TTL bounds bucket lifetime; premature eviction drops counters and lets extra requests slip through.
- **Q8:** `NOSCRIPT` confirms the node lacks the cached script and permits controlled source fallback; timeouts leave execution/mutation status unknown.
- **Q9:** No. Lua executes inside Redis and never creates cross-store ACID transactions spanning MongoDB/Cassandra/Neo4j.
- **Q10:** `SMEMBERS` loads the entire O(N) collection, spiking CPU/memory and stalling Redis; `SISMEMBER` checks one member directly.
- **Q11:** Functions help manage versioned server-side libraries, yet remain bound by CPU, memory, key-slot, and atomic/error-handling constraints.
- **Q12:** No. Integration tests against real Redis with concurrent connections inspecting final state are required.

## 16. Pre-Production Lua Script Checklist

1. **Define the invariant** and confirm why a single Redis command is insufficient.
2. **Keep scripts small**; favor O(1) or tightly bounded operation counts.
3. **Pass all keys via `KEYS`** and values via `ARGV`; never build key names dynamically from caller data.
4. **Validate before writing:** argument counts, schemas, key types, versions, ranges, statuses.
5. **Never assume rollback** if a runtime error strikes after an earlier write.
6. **Ban unbounded loops**, `KEYS`, `SMEMBERS`, or `HGETALL` on large keys inside scripts.
7. **Cap request sizes, reply sizes, key counts, memory, and concurrency** in Java.
8. **Understand `lua-time-limit`**, client timeouts, and how they differ from killing/rolling back.
9. **Ensure multi-key scripts share a Redis Cluster hash slot**; measure hot-slot skew.
10. **Package static, versioned scripts** with the app; reject arbitrary Lua source from APIs.
11. **Use `EVALSHA` with `NOSCRIPT` recovery** when leveraging the script cache.
12. **Maintain a fixed response contract** mapping applied/conflict/missing/schema-error.
13. **Never blindly retry non-idempotent scripts** after timeouts; implement operation IDs and reconciliation.
14. **Separate Redis caches/projections from authoritative stores** when strong durability is required.
15. **Enforce tenant scoping, ACLs, and TLS**; never log secrets or raw sensitive payloads.
16. **Monitor p95/p99, SLOWLOG, CPU, memory, replica lag, and conflict metrics.**
17. **Test on real Redis** for concurrency, wrongtype, TTL, error-after-write, and cache misses.
18. **If using Cluster**, test cross-slot errors and failovers on matching topology.
19. **Prepare runbooks for busy scripts** and reconciliation plans for unknown write outcomes.
20. **Consider alternative architectures** if strict rollback, cross-store transactions, or long-running processing is required.

## Conclusion

Lua scripts are a powerful Redis mechanism for **checking conditions and executing multiple commands free from interleaving**. In Java, they excel at versioned CAS, updating a Hash alongside a secondary index, or atomically binding TTLs to rate-limit counters. Yet **execution atomicity is not error rollback**, does not guarantee durability across replicas, and never spans Redis–MongoDB–Cassandra–Neo4j. Every script needs explicit `KEYS`, validated `ARGV`, tightly bounded execution, tested response contracts, and safe retry/idempotency policies. Choose `EVAL`/`EVALSHA` or Redis Functions based on deployment needs, while strictly controlling CPU, memory, timeouts, Cluster hash slots, and reconciliation. **Use Lua strictly for the narrow steps needing Redis-side atomicity; keep heavy processing, authorization, and cross-store coordination in their proper architectural layers.**
