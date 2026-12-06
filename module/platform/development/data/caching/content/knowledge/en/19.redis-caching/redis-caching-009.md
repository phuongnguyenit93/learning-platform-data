# Conditional Operations, Redis Transactions, and Lua Scripts

## 1. Why can individually valid Redis commands still produce wrong results?

Redis is very fast and supports many operations that are **atomic at the single-command level**. However, in distributed caching applications, a business action often spans several steps: checking if a key exists, reading the old version, writing a new value, setting a TTL, or deleting a lock only while still owning it. When those steps run as **separate commands**, requests from other JVMs can interleave in between.

Example of an app storing product config in Redis:

```text
App A: GET product:SKU-42      -> returns revision 41
App B: SET product:SKU-42 V42  -> writes revision 42
App A: SET product:SKU-42 V41  -> accidentally regresses to revision 41
```

No individual Redis command failed. The bug occurred because **"check state then write"** suffered a *race condition*. Likewise, if an instance whose distributed lock expired still sends `DEL`, it can delete a lock just acquired by another instance.

To address this, Redis offers several tools:

- **Conditional commands** such as `SET ... NX/XX`, `SET ... EX/PX`, `GETDEL`, or `GETEX`, reducing steps in simple cases.
- **`MULTI/EXEC`** to run a queued group of commands consecutively without interleaving from other clients while Redis executes the group.
- **`WATCH`** combined with `MULTI/EXEC` to detect changes and attempt writes via **optimistic concurrency control**.
- **Lua scripts** executed with `EVAL`/`EVALSHA` to combine **conditions and update operations** into a single atomic execution on Redis.

This lesson belongs to the **Redis for Caching** chapter of the **DATA_CACHING** module. In this module, caches are designed to lower latency and source load while controlling correctness, freshness, and capacity. Thus the goal is not issuing more Redis commands, but **choosing the right atomicity boundary for each invariant**, paired with TTLs, invalidation, cache stampede protection, and load limits.

After this lesson, you should:

1. Distinguish **single-command**, **Redis transaction**, **Lua script**, and **business database transaction** atomicity.
2. Know when to use `SET NX/XX` instead of manual `GET` followed by `SET`.
3. Use `WATCH/MULTI/EXEC` to guard versioned check-and-write, handle transaction aborts, and bound retries.
4. Write concise Lua scripts, declare `KEYS/ARGV` properly, and validate data types and TTLs.
5. Understand Redis Cluster limits, replication/failover, network errors, and server-blocking script costs.
6. Apply these with Java/Spring Data Redis, test races, and observe impacts on hit rates, p95/p99, and source QPS.

## 2. Concepts to separate before implementation

| Concept | Guaranteed unit | Does not guarantee |
| --- | --- | --- |
| **Atomic single command** | One Redis command runs un-interleaved by other clients | Multiple commands across two round trips share atomicity |
| **Conditional command** | Executes only if built-in command conditions match | Complex business conditions across multiple keys |
| **`MULTI/EXEC`** | Queued sequence runs consecutively without interleaving during `EXEC` | Rollback if an inner command raises a runtime error |
| **`WATCH` + transaction** | Detects modifications to watched keys before `EXEC`, enabling retries on conflict | Blocking other clients from writing; replacing DB transactions |
| **Lua script** | Commands inside a valid script run atomically relative to other clients | Rolling back earlier writes if a later error occurs in the script |
| **Redis Cluster** | Atomicity within supported shard/slot scope | Atomic transactions/scripts across independent shards |
| **Database transaction** | Commit/rollback boundary in the DB per its isolation level | Keeping Redis L1/L2 consistent with the DB automatically |

**Atomicity is not business consistency.** An atomic `SET` can still store the wrong price. An atomic Lua script can still write a stale snapshot if given outdated version info. Define upfront **which invariant must hold**: "only the owner releases the lock", "never regress data revision", "preserve TTL on update", or "accept a reservation at most once".

### 2.1. Example: three requirements with different invariants

```text
A. Create session if absent:
   Only 1 client succeeds in creating the initial session.

B. Update product cache:
   New dataRevision must not be smaller than the known revision.

C. Release distributed lock:
   Only the client holding the current token may delete the lock.
```

Requirement A is solved by a single `SET NX EX`. Requirement B needs version comparison, achievable with `WATCH/MULTI/EXEC` or Lua. Requirement C needs **token comparison and deletion in the same operation**, typically using Lua; plain `DEL` is insufficient.

## 3. Conditional `SET`: starting with the simplest solution

Redis supports key options on `SET`:

| Option | Meaning | Common Use Case |
| --- | --- | --- |
| `NX` | Write only if the key **does not exist** | Single initialization, temporary lease locks |
| `XX` | Write only if the key **already exists** | Updating an existing entry |
| `EX seconds` | Attach expiration in seconds | Cache with second-level TTL |
| `PX milliseconds` | Attach expiration in milliseconds | Leases or fine-grained TTL |
| `KEEPTTL` | Keep existing expiration when writing | Updating value without resetting TTL |
| `GET` | Return old value per `SET ... GET` contract | Replacement operations needing the prior value |

**`NX` and `XX` are mutually exclusive**; likewise, never combine conflicting expiration options in one command. Use exact syntax for your Redis deployment version and check return values rather than assuming every write succeeded.

### 3.1. One-time key initialization with inline TTL

```redis
SET product:SKU-42 "{\"revision\":41,\"priceVnd\":1590000}" NX EX 300
```

If the key is absent, Redis sets value and a 300-second TTL in **the same command**; if present, it does not overwrite. This beats:

```redis
EXISTS product:SKU-42
SET product:SKU-42 ...
EXPIRE product:SKU-42 300
```

because between `EXISTS` and `SET`, another client can write a fresh value; between `SET` and `EXPIRE`, the process can crash leaving a key without its expected TTL.

**Crucial note:** `NX` checks only whether the key exists **when the Redis command executes**, not whether the value matches the latest database version. If an old loader runs after invalidation deleted the key, `SET NX` can still reintroduce stale data. Preventing *stale fills* requires adding a version/generation fence.

### 3.2. Update only if the key currently exists

```redis
SET product:SKU-42 "{\"revision\":42,\"priceVnd\":1690000}" XX EX 300
```

`XX` avoids creating a new key if missing. It does not mean "write only if data revision is higher". Redis knows only **present vs. absent**, whereas revision rules belong to the app or a script.

### 3.3. Set TTL intentionally

A plain `SET key value` command can **strip the old TTL** of a key. To keep remaining TTL, use `KEEPTTL` where appropriate; to reset TTL from write time, use `EX`/`PX`.

```redis
SET catalog:home "v1" EX 120
TTL catalog:home

# Keep remaining TTL without resetting expiration.
SET catalog:home "v2" KEEPTTL
TTL catalog:home

# Set a new 180-second TTL.
SET catalog:home "v3" EX 180
TTL catalog:home
```

**Never apply `KEEPTTL` blindly to preserve an unintended "infinite TTL"**: if the key had no expiration, keeping TTL keeps it unexpired. Define policies per cache region and inspect command outputs.

### 3.4. Other single-command operations worth knowing

```redis
# Get and delete a string key in the same command (Redis >= 6.2).
GETDEL one-time:token:abc

# Get value while updating expiration (Redis >= 6.2).
GETEX session:abc EX 600

# Atomically increment counter by one.
INCR api:request-count
```

`GETDEL` only solves **fetching and deleting in Redis**, not replacing business checks (e.g., whether the token belongs to that user/tenant). `GETEX` fits certain sliding-TTL designs, yet must not infinitely renew lifetimes for data subject to a hard staleness cap.

## 4. Recognizing race conditions in `GET` then `SET`

A common buggy pattern for "only bump version":

```text
Client A:
  GET version(K) -> 41

Client B:
  SET version(K) 43

Client A:
  if 42 > 41 then SET version(K) 42

Final result: version 42 (regressed from 43).
```

`GET` and `SET` are atomic **individually**, yet **A's decision relies on a stale snapshot**. Two standard ways to ensure check and write cannot be interleaved are:

1. `WATCH` then `MULTI/EXEC`: optimistic retry if the key mutated.
2. Lua: read version, compare, and write inside one script.

For simpler needs, prefer built-in single commands like `SET NX` or `HSETNX` instead of writing scripts just to replicate built-in Redis commands.

## 5. `MULTI/EXEC`: consecutively executed command groups

A Redis transaction looks like:

```text
MULTI
  <queued write/read commands>
  <next command>
EXEC
```

After `MULTI`, commands typically reply `QUEUED`; Redis executes queued commands upon `EXEC`. **During `EXEC`, commands from other clients do not interleave between commands of that transaction on the same Redis server.**

Example updating a hash with TTL:

```redis
MULTI
HSET product:SKU-42 revision 42 priceVnd 1690000
EXPIRE product:SKU-42 300
EXEC
```

**The entire `MULTI … EXEC` sequence must travel on the same Redis connection.** Spawning a new `redis-cli` per line does not form a shared transaction. Commands in the block represent **one interactive Redis session**, not separate terminal invocations.

### 5.1. `MULTI` cannot branch arbitrarily on a queued `GET`

You cannot do:

```text
MULTI
GET product:SKU-42:revision   # reply here is QUEUED
if GET result < 42:            # client lacks the value to branch on
    SET product:SKU-42...
EXEC
```

Clients do not receive `GET`'s value mid-transaction to evaluate an `if` and queue conditional writes. To branch on current state, use **`WATCH` before the transaction** or a **Lua script**.

### 5.2. Redis transactions do not roll back completely like SQL

A major misconception: **`MULTI/EXEC` has no database-style rollback** when a command already ran during `EXEC` and a subsequent command hits a runtime error.

Example:

```text
MULTI
SET cache:a "new"
HSET cache:b field value   # cache:b may be a STRING -> WRONGTYPE
EXEC

SET cache:a may already have succeeded even though HSET errored at runtime.
```

Distinguish:

- Errors **detected at queue time** (e.g., invalid syntax) can abort the whole transaction before execution.
- Errors **during `EXEC` execution** (e.g., `WRONGTYPE`) do not undo prior successful commands.
- `DISCARD` cancels an **un-`EXEC`uted** transaction; it does not roll back already executed commands.

To use transactions safely, **validate key types, inputs, and preconditions**; design idempotency/repair for potential partial failures. Keep this same no-rollback limitation in mind when writing Lua scripts.

## 6. `WATCH`: optimistic locking on key mutations

`WATCH` monitors one or more keys prior to `EXEC`. If any watched key changes during the watch window, `EXEC` **does not run the transaction as intended** and returns an abort indicator per client contract.

Logic flow:

```mermaid
flowchart TD
    A["WATCH K on same connection"] --> B["GET revision(K)"]
    B --> C{"incomingRevision > current?"}
    C -->|No| D["UNWATCH and skip update"]
    C -->|Yes| E["MULTI; queue write and TTL commands"]
    E --> F["EXEC"]
    F --> G{"Did another client modify K before EXEC?"}
    G -->|No| H["Commit command group on Redis"]
    G -->|Yes| I["Transaction aborts, no write"]
    I --> J["Bounded retry with jitter/deadline"]
    J --> A
```

### 6.1. Minimal counter example

On the **same Redis connection**:

```text
WATCH stock:SKU-42
GET stock:SKU-42
  -> "7"

# Application checks value in code:
# if quantity >= 1 then send:
MULTI
DECR stock:SKU-42
EXEC

# If stock was modified by another client since WATCH:
# EXEC aborts, client must re-read/re-evaluate.
```

This example **only illustrates optimistic concurrency**, not a real checkout workflow: business inventory, reservations, payments, DB transactions, and idempotency need their own contracts. Simply keeping stock counts in a Redis cache does not make it the source of truth.

**Core rule:** read state **after calling WATCH** on the exact same watched connection. Never run `WATCH` on connection A, `GET` on B, and `EXEC` on C. Pooling/transaction libraries must pin one connection for the full interaction.

### 6.2. A competing client causes `EXEC` to abort

```text
Client A                   Client B
--------                   --------
WATCH counter
GET counter -> 10
                           INCR counter -> 11
MULTI
SET counter 11
EXEC -> ABORT
```

As a result, A **does not write** based on stale value 10. A can retry by re-reading 11, computing the new target, and starting another transaction. Never retry infinitely when multiple writers contend on a hot key; enforce deadlines, backoff/jitter, and/or consider an atomic command like `INCR` instead.

### 6.3. Key facts about WATCH

- Watches from `WATCH` until `EXEC` (or cancellation); `UNWATCH` cancels monitoring if you decide not to write.
- `EXEC`/`DISCARD` clears the connection's transaction/watch state.
- Expiration or eviction of a watched key can also abort transactions in modern Redis behavior; do not treat TTL/eviction as invisible to WATCH.
- `WATCH` **does not lock keys**, so other clients can still read/write normally; it only detects conflicts at commit time.
- Distinguish transaction aborts from Redis network errors: **receiving no `EXEC` reply does not prove the transaction did not run**.
- If a read saw `revision 42` yet the DB later committed 43 without updating Redis, `WATCH` can still succeed with 42. It observes only **changes inside Redis**, not unsynchronized DB updates.

## 7. `WATCH/MULTI/EXEC` or Lua: choosing by condition type

| Requirement | `WATCH/MULTI/EXEC` | Lua |
| --- | --- | --- |
| Versioned check-and-write on one key | Yes; client reads, compares, queues, `EXEC`s | Yes; checks and writes inside script |
| High contention on same hot key | May trigger many aborts/retries | Typically avoids retries from in-script interleaving |
| Round trips | Multiple trips between client and Redis | Single call once SHA/text is ready |
| Complex branching rules | App decides outside transaction | Lua decides server-side from live state |
| Long/CPU-heavy steps | Computable outside Redis, though widens conflict window | **Avoid**: long scripts block server for other clients |
| Redis Cluster | Restricted to supported node/slot | Script keys must fall in valid slot scope |
| Rollback on runtime error | No | No |
| Retry on lost response | Needs idempotency and state checks | Still needs idempotency and state checks |

**Do not choose Lua just thinking "Lua is faster at everything."** A single `SET NX PX` is both simpler and has clear atomicity; a script looping over 100,000 keys can perform worse than controlled chunked/pipelined commands.

## 8. Lua scripts: reading state and updating in one step

Redis supports running Lua via `EVAL`/`EVALSHA`. During normal script execution, Redis executes the script's commands atomically relative to other clients **within the Redis server running the script**.

Basic skeleton:

```lua
-- KEYS: list of Redis keys accessed by the script
-- ARGV: non-key input arguments
local key = KEYS[1]
local incoming = ARGV[1]

local current = redis.call("GET", key)
if current == incoming then
    return 0
end

redis.call("SET", key, incoming)
return 1
```

This script only illustrates `KEYS`, `ARGV`, `redis.call`, and return values; it **does not** guard data revisions or TTLs. Never use this illustrative snippet to protect data requiring monotonic versions.

### 8.1. Roles of `KEYS` and `ARGV`

Illustrative call:

```redis
EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'NX', 'EX', 60)" 1 cache:demo "hello"
```

Where:

- `1` is the **number of declared keys** following the script.
- `cache:demo` becomes `KEYS[1]`.
- `hello` is `ARGV[1]`.

**Every key touched by a script must be declared explicitly as a key**, never hidden inside `ARGV` or dynamically constructed bypassing the key-declaration contract. This is especially crucial in Redis Cluster for script routing and hash slot checks.

### 8.2. `redis.call` and `redis.pcall`

- `redis.call(...)` returns the result or raises a Lua/Redis error when a command fails.
- `redis.pcall(...)` lets the script catch an error object to inspect and handle.

Never swallow every error and keep writing as if nothing happened. If a script updated key A and then key B raises `WRONGTYPE`, **writes already made to A do not auto-rollback**. Validate inputs and key types **before the first write** wherever possible, minimize error branches, and keep scripts short.

## 9. Lua Example 1: only the current owner may release a distributed lock

The problem:

```text
t0: Client A SET lock:K token-A NX PX 3000 -> succeeds
t3: A's lease expires while A is paused
t4: Client B SET lock:K token-B NX PX 3000 -> succeeds
t5: Client A wakes up and runs DEL lock:K
    -> accidentally deletes lock belonging to B!
```

Never release a lock with bare `DEL` if another owner could take over after TTL. Use a unique token per acquisition and **atomically** compare-and-delete:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: unique token of the owner releasing the lock
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Acquisition example:

```redis
SET lock:product:SKU-42 "random-token-A" NX PX 3000
```

**Interpreting results:** the script returns `1` if the token matched and deleted, `0` if the lock vanished or belongs to another owner. `SET NX PX` can fail when the key already exists; never treat a failed reply as holding the lease.

### 9.1. A major race remains even with safe unlocking

Comparing tokens on unlock **does not stop an expired owner from causing side effects after lease expiry**. Client A can still write stale data to the DB/cache after B acquires the new lock. When preventing regressive writes or overwrites is mandatory, add:

1. **Monotonic version/fencing tokens** verified by the target resource.
2. Or source **data revisions** checked atomically at publish time.
3. Deadlines, late-result controls, and suitable retry/idempotency workflows.

**A random unlock token is not a monotonically increasing fencing token.** Locks only reduce concurrent loaders; they do not automatically guarantee data consistency across network partitions or stalled owners.

## 10. Lua Example 2: incrementing a counter and attaching TTL in one operation

Common pattern:

```redis
INCR api:limiter:user-42
EXPIRE api:limiter:user-42 60
```

If an application intends `EXPIRE` **only on key creation**, crashing/disconnecting after `INCR` before `EXPIRE` leaves an immortal key. Conversely, calling `EXPIRE` on every request turns it into a **per-hit sliding TTL**, unlike a **fixed window**.

Illustrative fixed-window counter with TTL anchored at first hit:

```lua
-- KEYS[1]: counter key partitioned by window/identity
-- ARGV[1]: window duration (seconds), positive integer
local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end

local n = redis.call("INCR", KEYS[1])
if n == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return n
```

**This is an expiring counter, not a full rate-limit policy.** Rejecting over-limit requests requires comparing `n` against the cap and handling the rejection path. Updating multiple windows/keys in Redis Cluster requires checking hash slots. If a pre-existing key lacked a TTL, the `n == 1` branch won't repair it; add detection/repair rules if anomalous entries can exist.

### 10.1. Fixed windows have boundary burst effects

A 100-requests/60-second fixed-window cap can allow nearly 200 requests straddling two window boundaries. When smoother limiting is needed, consider sliding windows or token buckets, weighing memory, Redis command counts, and required accuracy.

**Never use this cache counter as a billing ledger, inventory tracker, or financial truth** without proper transactional/durability guarantees.

## 11. Lua Example 3: preventing cache revision regression

A classic **cache-aside** problem: the database committed revision 43 and published invalidation, yet an old loader still holds revision 42. If the cache only runs:

```redis
DEL product:SKU-42
SET product:SKU-42 "{\"revision\":42}"
```

the old loader can **re-insert V42 after `DEL`**, starting a fresh TTL and breaking freshness. Even `SET NX` fails here because the key was just deleted.

A stronger approach stores a **minimum allowed revision** (*floor revision*) separate from the entry and checks it on write:

```text
product:{SKU-42}:entry = HASH { revision, payload }
product:{SKU-42}:floor = STRING minAllowedRevision

Loader may publish only when:
  incomingRevision >= floorRevision
  and incomingRevision >= revision of existing entry
```

Keys share hash tag `{SKU-42}` so they land in the **same Redis Cluster hash slot** if deployed in Cluster mode.

### 11.1. Lua compare-and-publish

```lua
-- KEYS[1] = product:{SKU-42}:entry  (Redis hash)
-- KEYS[2] = product:{SKU-42}:floor  (Redis string)
-- ARGV[1] = incomingRevision       (positive integer)
-- ARGV[2] = serializedPayload      (string)
-- ARGV[3] = ttlMs                  (positive integer)

local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or incoming < 1 or not ttl or ttl < 1 then
    return redis.error_reply("invalid revision or TTL")
end

-- Precondition: namespace holds expected data types.
local entryType = redis.call("TYPE", KEYS[1]).ok
local floorType = redis.call("TYPE", KEYS[2]).ok
if (entryType ~= "none" and entryType ~= "hash")
   or (floorType ~= "none" and floorType ~= "string") then
    return redis.error_reply("unexpected Redis key type")
end

local floor = tonumber(redis.call("GET", KEYS[2]) or "0")
local current = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")
if not floor or not current then
    return redis.error_reply("corrupt stored revision")
end

if incoming < floor or incoming < current then
    return 0  -- Reject stale/regressive result.
end

redis.call("HSET", KEYS[1],
    "revision", ARGV[1], "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

The script returns `1` on write and `0` when a late version fails checks. Writing the hash and TTL happen within the same script execution relative to other clients.

**Limitations requiring dedicated design:**

- `floor` does not auto-increment: writers must raise it when a new revision commits and needs invalidation, following a **never-decrease** rule.
- If `floor` is lost to TTL, eviction, or failover, old loaders can be accepted again. Never assign a short TTL to a fence while old jobs might still complete.
- There is a **gap after DB commit before Redis receives the new floor**; scripts cannot see new DB rows directly. Stronger guarantees require different read/write protocols or contracted outage handling.
- Lua's `tonumber` has precision limits on huge numbers; if revisions exceed exact representable integer ranges, use suitable lexical/version encodings.
- The script assumes `entry` is a hash and `floor` is a string; never share namespaces with conflicting types.
- Both keys must share a hash slot in Redis Cluster; design hash tags carefully to avoid funneling the entire cluster onto one hot slot.
- Redis-side version checks still **do not create an atomic transaction between Redis and the database**.

### 11.2. Raising the watermark and invalidating older entries

A companion script can perform:

```lua
-- KEYS[1] = entry hash; KEYS[2] = floor string
-- ARGV[1] = newlyCommittedRevision
local nextRev = tonumber(ARGV[1])
if not nextRev or nextRev < 1 then
    return redis.error_reply("invalid revision")
end

local t1 = redis.call("TYPE", KEYS[1]).ok
local t2 = redis.call("TYPE", KEYS[2]).ok
if (t1 ~= "none" and t1 ~= "hash")
   or (t2 ~= "none" and t2 ~= "string") then
    return redis.error_reply("wrong key types")
end

local previous = tonumber(redis.call("GET", KEYS[2]) or "0")
local cached = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")
if not previous or not cached then
    return redis.error_reply("corrupt revision metadata")
end

if nextRev > previous then
    redis.call("SET", KEYS[2], ARGV[1])
end
if cached > 0 and cached < nextRev then
    redis.call("DEL", KEYS[1])
end
return math.max(previous, nextRev)
```

Updating the floor and deleting lower-version entries happen **without other clients interleaving on the same Redis server**. However, if DB committed yet the floor-bump event hasn't arrived, readers can still see the older entry. For **read-your-writes**, requests can carry `minRequiredRevision` to reject stale cache entries proactively even before invalidation propagates.

Under heavy load, **both scripts must be treated as educational examples needing testing**, especially for schemas, version overflow, key eviction, Redis topology, failover, and writer coordination. Never drop them straight into payment flows without proving the full consistency contract.

## 12. Placing consistency barriers at the right point

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Database
    participant W as Writer
    participant R as Redis
    L->>DB: SELECT K (gets revision 42)
    Note over L: Pauses before publish
    W->>DB: UPDATE K -> revision 43, COMMIT
    W->>R: Raise floor K = 43 and invalidate old entry
    L->>R: Lua publish revision 42
    R-->>L: 0 (rejected by fence)
    Note over R: Prevents V42 re-entering cache after floor 43 applied
```

In this model, Redis blocks regression **once it has observed floor 43**. Distinguish three separate instants:

1. **DB COMMIT:** authoritative source has revision 43.
2. **Redis floor/invalidation update:** Redis learns revision 43.
3. **Other Caffeine L1s/readers update:** other JVMs start rejecting older revisions.

No Redis Lua operation makes these three instants **simultaneous**. For strict requirements, define acceptable lag windows, transactional outbox/event replay, session watermarks, or authoritative source reads. **Never market "Lua atomic" as "system-wide linearizable".**

## 13. Scripts are atomic yet do not roll back on runtime errors

This is an especially dangerous misconception. Lua scripts block interleaving from other clients, yet Redis **does not automatically roll back all side effects of a partially executed script** if a runtime error strikes later.

Faulty example:

```lua
-- KEYS[1] is a valid counter.
-- KEYS[2] may currently be a string, not a hash.
redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "lastSeen", "yes") -- can raise WRONGTYPE
return 1
```

If `INCR` incremented the counter and `HSET` then failed with `WRONGTYPE`, do not expect Redis to **decrement the counter back**. The client receives a script error while data has already mutated.

**Mitigating the risk:**

1. Validate **all key types**, parameters, bounds, and version preconditions **before the first write**, within reason.
2. Avoid bundling unrelated writes in one script; keep invariants small and focused.
3. Define **idempotency** when clients may retry after timeouts or missing replies.
4. Track script errors with metrics and maintain repair procedures for possible partial states.
5. When true cross-system transactions (Redis + database) are needed, scripts cannot replace an appropriate commit/sync protocol.

A version checking key types upfront:

```lua
local counterType = redis.call("TYPE", KEYS[1]).ok
local hashType = redis.call("TYPE", KEYS[2]).ok

if (counterType ~= "none" and counterType ~= "string")
   or (hashType ~= "none" and hashType ~= "hash") then
    return redis.error_reply("unexpected key types")
end

-- After validation, still normalize numeric checks and data properly.
local previous = redis.call("GET", KEYS[1])
if previous and not tonumber(previous) then
    return redis.error_reply("invalid counter")
end

local nextValue = redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "lastSeen", tostring(nextValue))
return nextValue
```

This guards against obvious formatting errors; it does not prove resource/quota/limit errors cannot arise after writing. Where high correctness is required, **never rely on nonexistent automatic rollbacks**.

## 14. Scripts must stay short: atomicity has a price

Lua scripts run on Redis keeping inner commands **un-interleaved by other clients**. In return, an overly long script keeps the server busy, forcing all other clients' reads/writes to wait and spiking p95/p99.

### 14.1. Never put heavy work inside scripts

Avoid:

- Scanning millions of keys or huge collections in one invocation.
- Parsing huge JSON or doing heavy math in Lua instead of preparing data in the application.
- Writing loops unbounded by client-supplied inputs.
- Calling a script **per item in a massive batch** without weighing network/CPU cost.
- Packing complex, hard-to-test business logic into one Redis script.

Choose small scripts such as **compare-and-delete**, **compare-and-put**, **counter + TTL**, and **token/fence checks**, with bounded keys and complexity.

### 14.2. What if a script runs too long?

Redis provides slow/long-running script detection and diagnostics matching the running version. Once a script has executed writes, **do not assume you can safely kill it and revert all changes**. Bounding work by design is far more reliable than relying on "kill script" during an outage.

If scripts saturate Redis CPU, a cache meant to **lower latency** becomes the reason the whole service slows down. Monitor `SLOWLOG`, Redis latency, CPU, and script timeout rates alongside business timing.

## 15. `EVAL`, `EVALSHA`, and Redis Functions

Three common ways to execute server-side Redis logic:

| Mechanism | How it works | When to use |
| --- | --- | --- |
| `EVAL script numkeys keys args` | Sends script source inline with each call | Examples, short scripts, or library-managed dispatch |
| `EVALSHA sha numkeys keys args` | Invokes a script already cached by SHA on server | High-frequency script calls, avoiding resending source |
| Redis Functions / `FCALL` | Registers Redis-managed function libraries where supported | Managing server-side logic as versioned libraries with deployment lifecycles |

### 15.1. The script cache is not durable application memory

`EVALSHA` can return `NOSCRIPT` if the handling Redis server lacks that SHA, such as after restarts/failovers or script-cache clears per policy/version. Clients must **reload or fall back to `EVAL`** per library contract rather than returning HTTP 500 endlessly just because the server lacked the script.

`SCRIPT LOAD` loads a script into the server's script cache and returns its SHA; it **does not execute the script**, so "load succeeded" does not test business correctness.

### 15.2. Versioning and deploying scripts

When changing hash structures or adding floor keys:

1. Version Lua script contents **alongside the application code** calling them.
2. Preserve compatibility while old and new pods coexist during rolling deploys, or split namespaces.
3. Test scripts against legacy data, missing keys, wrong types, and abnormal TTLs.
4. Emit metrics tagged by low-cardinality **script name/version**.
5. Handle `NOSCRIPT` and bounded retries; never build script code or key names from unvalidated user input.

**Never concatenate user input directly into Lua source** per request; pass data via `ARGV` and validated key names via `KEYS`. This prevents escaping/injection bugs and keeps script text constant for SHA caching.

### 15.3. Redis Functions do not solve cross-source transactions

Moving Lua into Redis Functions instead of `EVAL` changes server-side lifecycle management; it **does not** make Redis updates atomic with PostgreSQL/MySQL or keep all replicas synced across network partitions.

## 16. Redis Cluster: all involved keys must sit within supported boundaries

Redis Cluster distributes keys across **hash slots**. A script touching two keys must never assume it can read a key on one shard and write a key on another inside a single Redis transaction.

Example keys not guaranteed to share a slot:

```text
product:SKU-42:entry
product:SKU-42:floor
```

These two keys can map to different slots. To run multi-key atomic ops on Redis Cluster, design consistent hash tags:

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:floor
product:{tenant-A:SKU-42}:lock
```

The portion inside `{...}` determines the slot per Redis Cluster hash tag rules. Keys with identical tags share a slot and can participate in cluster-supported multi-key operations.

### 16.1. Never use one global hash tag for the entire system

Never put all keys under `{products}` just so any script can touch multiple keys: that can funnel all load and memory for every product into **one slot**, creating a hot shard and destroying distribution.

Choose tags by **the unit requiring atomic updates**: e.g., tenant + product ID when a product's entry/floor/lock must interact. If business rules demand transactions across multiple products in different slots, **redesign data boundaries or use a different coordinator**; Redis does not offer cluster-wide atomic transactions across independent shards via standard `EVAL`.

### 16.2. `WATCH/MULTI/EXEC` also have cluster limits

Not only Lua — multi-key Redis transactions must stay within supported cluster/node scopes. **Never open a Redis connection to node A to WATCH a key living on node B and assume concurrent protection.** Cluster-aware clients must route to the right slot and handle redirects/failovers.

### 16.3. Redis hash slots are not security boundaries

Putting `tenant-A` in a key/tag only helps partitioning or identification. It **does not authenticate** the tenant, prevent the application from touching another tenant's key, or replace ACLs. Access checks and key canonicalization still happen in the service/adapter before invoking scripts.

## 17. Java/Spring Data Redis: invoking scripts via an explicit contract

In Spring Data Redis, Lua runs via `StringRedisTemplate`/`RedisTemplate` and `RedisScript`. Example **service wrapper** using compare-and-delete:

```java
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class RedisLeaseService {
    private static final String UNLOCK_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> unlockScript;

    public RedisLeaseService(StringRedisTemplate redis) {
        this.redis = redis;
        this.unlockScript = new DefaultRedisScript<>();
        this.unlockScript.setScriptText(UNLOCK_LUA);
        this.unlockScript.setResultType(Long.class);
    }

    public boolean releaseIfOwned(String lockKey, String ownerToken) {
        Objects.requireNonNull(lockKey);
        Objects.requireNonNull(ownerToken);

        Long deleted = redis.execute(
            unlockScript,
            List.of(lockKey),
            ownerToken
        );
        return Long.valueOf(1L).equals(deleted);
    }
}
```

This snippet requires Java supporting text blocks and configured Spring Data Redis with string serializers. The script only releases the lock when the token matches; it **does not** acquire locks and **does not** provide fencing for database writes. Keys/tokens must be created and validated by trusted services, never letting clients arbitrarily delete someone else's lock.

### 17.1. Why instantiate script objects once?

There is no need to construct a new `DefaultRedisScript` on every request. Manage scripts as versioned components, unit/integration test them individually, and rely on clients/frameworks supporting `EVALSHA` with fallback as needed. `execute` can return `null` in certain execution modes/pipelines; the service must define explicit result-handling contracts.

### 17.2. When using RedisTemplate with non-string data

`RedisTemplate<K,V>` configures serializers for keys, values, and hash fields/values. If Lua expects `ARGV[1]` to be a **revision string**, yet the template uses JDK serialization or quoted JSON, the script can receive bytes that fail numeric/raw checks. **Align serializers with the Lua contract**, especially when pairing `StringRedisTemplate` for string metadata with Lua hash fields.

A solid wrapper should:

1. Validate `tenantId`, `sku`, revision, and TTL;
2. Build entry/floor keys sharing the same hash tag;
3. Serialize payloads using a versioned format/schema;
4. Execute the Redis script;
5. Separate `1=published`, `0=stale rejection`, and exceptions;
6. Emit metrics without logging sensitive payloads;
7. Serve data strictly per the request's **freshness contract**.

### 17.3. `@Cacheable` does not replace compare-and-set

`@Cacheable`, `@CachePut`, and `@CacheEvict` provide caching abstractions, yet **do not inspect payload revisions**, do not run multi-key Redis transactions, and do not join databases in a two-system atomic transaction.

When **revision-based CAS** is needed in Redis, build a dedicated adapter/service using Lua or `WATCH`, and integrate it testably into the cache path. Note especially that `@Cacheable(sync = true)` is not a fenced distributed lock across replicas.

## 18. Redis transactions vs. Spring/database transactions

Suppose business logic updates a database then invalidates Redis:

```text
T1: SQL UPDATE product SET revision=43
T2: SQL COMMIT
T3: Redis Lua bumps floor=43, invalidates old cache
```

If Redis is unreachable at T3, **the SQL COMMIT at T2 already happened**. Neither `DISCARD` nor any Lua script can roll back committed SQL.

Similarly, running Redis `MULTI/EXEC` first and then rolling back the database transaction leaves Redis mutated while the source rolled back. Therefore, **design ordering and recovery explicitly**:

- **Post-commit invalidation** for cache-aside, preventing readers from loading pre-commit DB state after premature deletes.
- **Transactional outbox** when invalidation intent must survive process crashes after DB commit.
- **Version/generation fences** when stale loaders can rewrite cache entries.
- **Idempotent event handlers** so redelivered or out-of-order events never lower revisions.
- **Read-your-writes/`minRevision`** on requests when business logic cannot tolerate reading older data before events arrive.

### 18.1. `@Transactional` does not make Redis and SQL atomic

A Spring method annotated with `@Transactional` does not automatically create a two-phase commit spanning SQL and Redis. Spring Cache may defer cache operations to transaction boundaries in some configurations, yet that **is not equivalent** to a distributed transaction with atomic rollback. Inspect your exact cache manager, transaction synchronization, and error-handling strategy.

## 19. Network errors: receiving no reply does not mean the command didn't run

When a client sends `EVAL`, `EXEC`, or `SET NX` and times out, at least two possibilities exist:

1. The command **did not run** because the connection failed before reaching Redis.
2. The command **did run** and mutated data, yet the reply was lost or missed the deadline.

In that scenario, **blind retries** can repeat side effects. For example, an `INCR` script succeeded yet the client missed `1`; retrying increments the counter **twice**.

### 19.1. Designing retries by idempotency

| Operation | Safe to retry with same inputs? | Notes |
| --- | --- | --- |
| `SET K V` | Usually idempotent on **final value**, not necessarily TTL | Re-applying `EX/PX` shifts expiration time |
| `DEL K` | Usually idempotent on final absent state for an isolated key | Yet if deleted and recreated by a new owner, a retried DEL deletes the wrong copy |
| `SET NX lock token PX` | Retries must verify the same token and lease state | Never infer from a timeout that the lock wasn't acquired |
| `INCR` | **No** | Retries can double-increment |
| Lua revision compare-and-put | Can be value-idempotent if guarding revision and payload | Extending TTL or other side effects may still be non-idempotent |
| Lua token compare-and-delete | Usually safer than bare DEL under owner races | Token alone is insufficient to fence external writes |
| `WATCH/MULTI/EXEC` | Depends on inner commands and post-timeout state | Never treat a response timeout as a verified abort |

When **exactly-once per business request** is required, use idempotency keys and a result table/record protected **at the authoritative source**. Never claim "Lua makes all retries run once" unless the script tracks request IDs.

### 19.2. Connection pools and `WATCH`

For `WATCH` transactions:

- Pin the exact same connection from WATCH through EXEC/DISCARD;
- Never leak a connection still in transaction state to unrelated requests;
- On exceptions, clear transaction/watch state if possible or discard unsafe connections instead of returning them to the pool;
- Never retry while session state is ambiguous;
- In clusters, route to the proper node/slot and handle topology shifts.

Java clients manage connections differently; use the proper transaction APIs rather than assuming calling `multi()` lets the framework swap connections freely.

## 20. Performance and cost: Lua cuts round trips, yet adds Redis CPU work

Two contrasting cost profiles:

**Client-side optimistic transaction**:

```text
WATCH -> GET -> (client compares) -> MULTI -> queue SET/EXPIRE -> EXEC
=> Multiple round trips, potential aborts/retries under contention.
```

**Lua**:

```text
EVALSHA script 2 keys, 3 args
=> Single client call; comparison and writes execute inside Redis.
```

Lua cuts round trips and avoids check-then-set races, yet consumes server CPU and blocks other clients while running. Choose based on:

- Keys/commands per op and condition complexity;
- Contention frequency on hot keys;
- Network RTT between app and Redis;
- Redis server CPU, memory, and p95/p99 latency;
- `WATCH` retry cost vs. script execution cost;
- Script versioning/maintainability and error handling;
- Whether Redis Cluster spans multiple shards.

### 20.1. Pipelining differs from transactions

Redis **pipelining** sends multiple commands without waiting for each reply, cutting round trips. However, **ordinary pipelining does not guarantee atomicity** across the sequence: other clients' commands can interleave depending on Redis execution and packet arrival.

| Tool | Cuts round trips? | Atomic command group? | Branch on live state inside? |
| --- | --- | --- | --- |
| `SET NX EX` command | Yes, single command | Yes | Only built-in conditions |
| Pipelining commands | Yes | **Not automatically** | No cross-command branching |
| `MULTI/EXEC` | Can cut trips if supported by client | Yes, within Redis server | Cannot branch on queued replies |
| `WATCH/MULTI/EXEC` | Usually multiple trips | Yes at `EXEC` if un-aborted | Client decides before `MULTI` |
| Lua `EVAL/EVALSHA` | Yes, single call | Yes, within supported scope | Can inspect and branch inside Redis |

**Never turn every cache operation into a huge script just to shave latency.** If you only need to initialize an expiring key, `SET NX EX` is usually better.

## 21. Operational observability for Redis and scripts

Metrics worth tracking:

| Metric / Source | Meaning |
| --- | --- |
| `redis_command_duration` by command family | p95/p99 of `SET`, `EVALSHA`, `EXEC`, and `GET` |
| `redis_script_error_total` | Lua errors, wrong types, NOSCRIPT, quota errors |
| `redis_script_rejected_stale_total` | Older revisions rejected by Lua |
| `redis_watch_exec_aborted_total` | Contention rate causing transaction aborts |
| `redis_script_calls_total` by script version | Script invocation rate per region |
| `redis_slowlog_entries` | Slow scripts/commands requiring analysis |
| `redis_cpu_usage` / `command_latency_p99` | CPU saturation or slow scripts |
| `redis_cluster_crossslot_error_total` | Key hash-slot design errors |
| `redis_connection_errors_total` | Timeouts/network/failovers, avoiding confusing errors with misses |
| `cache_hit_rate`, `db_origin_qps` | Whether scripts/caching actually reduce source load |
| `cache_stale_fill_blocked_total` | How many old loaders fences stopped |
| `cache_revision_mismatch_total` | Whether cache ever returned an under-versioned entry |

Metric names are **illustrative**; Redis/Spring do not export all of these automatically. Redis `INFO stats` includes instance-level counters like `keyspace_hits` and `keyspace_misses`, yet **never treat them as one cache region's or Caffeine L1's hit rate**.

### 21.1. Symptom-based alerting, not single ratios

Examples:

```text
If:
  EVALSHA p99 spikes
  and Redis CPU is high
  and timeouts rise
=> Check newly deployed scripts, loops, hot keys, SLOWLOG.

If:
  WATCH aborts rise
  while Redis CPU stays normal
=> Likely single-key contention; consider Lua or redesigning keys.

If:
  Lua stale rejections rise after invalidation
  while source QPS and error responses stay stable
=> Fencing may simply be blocking slow old loaders properly.
```

Do not turn every stale rejection into an incident: it can be **normal, expected behavior** with concurrent loaders. Correlate with latency, request errors, database versions, and retry counts.

## 22. Concurrency and reproducible fault testing

Prefer **barriers/latches** to enforce deterministic interleavings across clients; never run a random `sleep` loop and conclude an algorithm is race-free.

### 22.1. `SET NX`: only one client wins

```text
Spawn 100 concurrent clients:
  SET test:owner token-i NX PX 3000

Assert:
  Exactly one client receives success
  provided no expiration occurs during the test window.
  Remaining clients must not assume they hold the lock.
```

Note: if the test outlasts the TTL, another client can acquire the lock after expiry; tests must **bound execution time and launch timing** to assert a single winner.

### 22.2. Race between `GET` and `SET`

```text
Client A reads revision 41 and pauses.
Client B updates to revision 43.
Release A to attempt publishing revision 42.

Baseline GET+SET test:
  May observe cache regressing 43 -> 42.

Lua CAS/floor test:
  Revision 42 must not overwrite 43.
```

### 22.3. Contended `WATCH` transaction

```text
A WATCH counter
A GET counter = 10
B INCR counter -> 11
A MULTI, queue SET counter=11, EXEC

Assert:
  A's EXEC aborts / does not apply SET from stale snapshot.
  A retries only after re-reading.
```

### 22.4. Lua unlock does not delete a new owner's lock

```text
A acquires lock K with token-A, short lease.
Simulate A's lease expiring.
B acquires lock K with token-B.
A invokes release(token-A) script.

Assert:
  script returns 0
  lock K still holds token-B
  B can release it with token-B.
```

### 22.5. Script fails after a write

```text
Run test script:
  INCR counter:test
  HSET key holding STRING -> WRONGTYPE

Assert:
  client observes runtime error
  counter may already be incremented
  test verifies there is no automatic rollback.
```

Run destructive error tests strictly in an **isolated namespace/environment**; never deploy intentionally failing scripts to production Redis.

### 22.6. Protecting data after invalidation

```text
F1 reads DB revision 42, pauses before PUT.
Writer COMMITs revision 43 and bumps floor in Redis.
F2 loads revision 43.
F1 resumes calling Lua compare-and-publish.

Assert:
  F1 receives rejected status
  cache does not regress from 43 to 42
  no stale future/lock deletes the newer state.
```

### 22.7. Testing Redis Cluster hash slots

```text
Valid case:
  product:{tenant-A:SKU-42}:entry
  product:{tenant-A:SKU-42}:floor
  -> same hash slot, multi-key script succeeds.

Invalid case:
  product:tenant-A:SKU-42:entry
  product:tenant-A:SKU-42:floor
  -> must not be assumed always in the same slot.
```

Test `CROSSSLOT` and topology redirects on a **test-allocated cluster**. Never use `FLUSHALL` or disrupt production clusters just to prove a scenario.

### 22.8. Testing lost replies after commit

```text
Redis already executed script INCR or EXEC.
Network layer drops reply before client receives it.
Client retries per policy.

Assert:
  For non-idempotent ops, effects are not silently doubled.
  Request ID/dedup or reliable state reconciliation exists.
```

### 22.9. Multi-instance and Redis outage tests

- Multiple pods loading one cache key: verify distributed locks/single-flight have bounds and fencing if needed.
- Redis disconnect during invalidation: if DB committed, never assume Redis committed; use outbox/catch-up where required.
- Redis failover: if primary ACKed before replica synced, never promise stronger guarantees than the topology provides.
- Caffeine L1 + Redis L2: Lua ops on L2 do not clear L1s on other JVMs automatically.

## 23. Common mistakes and fixes

| Mistake | Risk | Better Approach |
| --- | --- | --- |
| `GET` then `SET` to "write if absent" | Another client interleaves | Use `SET NX` |
| `SET` value then `EXPIRE` in two unguarded commands | Key may persist without TTL on crash | `SET EX/PX` or matching transaction/script |
| Assuming `SET XX` checks data revision | Regresses versions | `WATCH`/Lua with revision/floor |
| Using `MULTI` when needing to branch on queued `GET` | No reply available to branch on | `WATCH` before `MULTI` or Lua |
| Assuming `EXEC` rolls back on `WRONGTYPE` | Partially mutated state | Validate and maintain repair workflows |
| Retrying `INCR` after timeout without idempotency | Double-counting | Dedup/request ID, reconciliation |
| Using `DEL` to unlock TTL leases | Expired owner deletes new owner's lock | Lua compare-token-and-delete |
| Treating random tokens as fencing tokens | Expired owner still writes stale data | Fencing/version checks at write target |
| Long Lua scripts or huge scans | Blocks Redis, hurts p99 | Small, bounded scripts, track SLOWLOG |
| Hiding Redis key names in `ARGV` | Breaks routing/key contract | Declare keys via `KEYS` |
| Scripts touching cross-slot keys in Cluster | `CROSSSLOT`/non-atomic failure | Hash tags per atomic group |
| One global hash tag for all cache entries | Hot shard, poor distribution | Tag by small tenant+entity/group |
| Ignoring `NOSCRIPT` | Failures after restarts/failovers | Client reloads/falls back to `EVAL` |
| Using Lua expecting DB+Redis transaction | Wrong commit boundary | Outbox, post-commit invalidation, version guards |
| Floor revision with overly short TTL | Old loaders write again once fence vanishes | Retain/recover watermark per lifecycle |
| Treating Redis command errors as cache misses | Sends overload to DB | Classify network/timeout errors, backpressure |
| Watching only Redis `keyspace_hits` | Misses L1, stale reads, or script errors | Observe per tier, source, and correctness |

## 24. Self-Check and Exercises

**Q1.** Why are `EXISTS K` then `SET K V` over two round trips not equivalent to `SET K V NX`?

**Q2.** When using `SET K V`, is the existing TTL always kept? Which option preserves TTL?

**Q3.** What does `MULTI/EXEC` guarantee? Does a `WRONGTYPE` runtime error inside `EXEC` roll back prior successful commands?

**Q4.** A client called `WATCH K`, read revision 41, and another client updated K to revision 43. What happens when the first client runs `EXEC` to write 42?

**Q5.** Why can't you use the result of a `GET` queued **inside `MULTI`** in an `if` statement in application code to queue conditional commands?

**Q6.** Why can a Lua script make compare-and-put atomic in Redis without automatically creating a consistent transaction with the source database?

**Q7.** Owner A holds a TTL lock, lease expires, B acquires the new lock. What goes wrong if A calls `DEL lock`? What condition does the script need?

**Q8.** Is unlocking via compare-token-delete sufficient if A keeps writing stale data after lease expiry? What else is needed?

**Q9.** Lua runs `INCR` then `HSET` hits `WRONGTYPE`. Does the incremented counter revert to its old value automatically?

**Q10.** In Redis Cluster, why are `product:{SKU-42}:entry` and `product:{SKU-42}:floor` better suited for multi-key scripts than untagged keys?

**Q11.** If `EVALSHA` returns `NOSCRIPT` after failover, what should the application do? Should it assume Redis lost all cached data?

**Q12.** Does `SET NX` stop an old loader from writing revision 42 after a writer committed 43 and deleted the cache key?

**Q13.** Client times out after `EXEC`. Can we be sure the transaction never ran? If operations are non-idempotent, what is needed?

**Q14.** Why can a script looping over 500,000 keys slow the whole system despite taking only one round trip?

**Q15.** Do `@Transactional` and a Redis `EVAL` inside the same Spring method guarantee atomic rollback of both SQL and Redis?

### Suggested Answers

1. Another client can create or modify the key between the two commands; `SET NX` checks and writes in one command.
2. **No.** Plain `SET` normally removes prior TTL; use `KEEPTTL` when policy wants preservation.
3. Queued commands execute consecutively on Redis at `EXEC` without interleaving from other clients; it **does not** auto-rollback prior succeeded commands when a later one hits a runtime error.
4. `EXEC` **aborts**, refusing to write revision 42 over a mutated snapshot; the client must re-read and handle contention.
5. Commands in MULTI reply `QUEUED`; the client does not receive GET's value until EXEC runs.
6. Lua's atomicity boundary covers only the supported Redis server/slot, with no control over external DB transactions.
7. A can delete B's lock; the script must compare the stored token with A's token and DEL only if matched.
8. **Not sufficient.** Fencing tokens or data revision/version guards at the write target are needed to reject expired owners.
9. **No.** Redis Lua does not auto-rollback side effects executed prior to an error.
10. Matching hash tags map to the same hash slot, enabling cluster-supported multi-key operations.
11. Reload the script or fall back to controlled EVAL; `NOSCRIPT` only means the server lacks the cached script source, not that the keyspace was wiped.
12. **No.** Once the key is deleted, the old loader can win NX. A floor/version fence is needed.
13. **No.** The command may have executed while the reply was lost. Idempotency or authoritative reconciliation is needed before retrying.
14. Atomic scripts block Redis execution while running, stalling other clients' commands even though only one round trip occurred.
15. **No.** They are two separate commit systems; outbox/invalidation and consistency designs are needed.

## 25. Pre-Production Checklist

- [ ] Identify **invariants** per cache region: existence, revision, ownership, TTL, or snapshot.
- [ ] Prefer built-in conditional Redis commands (`SET NX/XX EX/PX`, `GETDEL`) before writing custom scripts.
- [ ] Never use `GET`-then-`SET` for atomic conditions under concurrent writers.
- [ ] With `WATCH/MULTI/EXEC`, pin the **same connection**, bound aborts/retries, and handle ambiguous responses.
- [ ] Never assume `EXEC` or Lua auto-rolls back after writes on runtime errors.
- [ ] Every Lua script contracts `KEYS/ARGV` explicitly and validates inputs, key types, and versions.
- [ ] Never span multiple Redis Cluster slots inside a script/transaction expecting atomicity.
- [ ] Scope hash tags to the entity group needing atomicity, avoiding one global hot slot.
- [ ] Version, test, monitor `NOSCRIPT` for, and manage deployments of scripts.
- [ ] Never run network calls, heavy CPU work, or unbounded loops inside Lua.
- [ ] Lua lock releases verify tokens; write targets enforce fencing/version guards if needed.
- [ ] Configure proper TTLs on cache entries and prevent unexpected loss of fences/leases.
- [ ] Post-DB-commit cache writes/invalidations use outbox/replay where consistency requires.
- [ ] Retries enforce idempotency, deadlines, backoff/jitter, and source load limits.
- [ ] Test concurrent contention, WRONGTYPE, lost replies, Redis failovers, and cluster hash slots.
- [ ] Dashboards track Redis latency, script errors, transaction aborts, stale rejections, and DB/source QPS.
- [ ] Maintain fail-safe paths on Redis errors; never turn cache errors into DB stampedes.

**Conclusion:** For **DATA_CACHING**, Redis offers multiple correctness safeguards: **conditional commands** for simple cases, **`WATCH/MULTI/EXEC`** for optimistic concurrency, and **Lua scripts** for complex server-side check-and-write in one atomic operation. They prevent write races, preserve TTLs, unlock safely by owner, and block stale refills after invalidation. Yet every guarantee has **boundaries**: Redis scripts do not auto-rollback, do not create cross-database transactions, do not eliminate network/failover anomalies, and can stall Redis if too slow. Choosing the smallest mechanism preserving each invariant, testing real races, designing versioning/fencing, and measuring both performance and freshness is how Redis serves distributed caches safely.
