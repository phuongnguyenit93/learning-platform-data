# Declaring KEYS, ARGV, and Key Access Rules in Redis Lua and Functions

Lua scripting lets you combine a sequence of Redis operations into **a single server-side execution**: checking values, evaluating conditions, and modifying data without sending multiple requests from a Java application. Redis Functions bring that model into server-registered functions. The key requirement for writing them correctly—especially on **Redis Cluster**—is distinguishing **the keys the program will access** from **the input values used for processing**.

Within the **Lua and Functions** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, this lesson focuses on two concepts:

- **`KEYS`**: the list of **Redis key names** explicitly declared by the client for the script to access.
- **`ARGV`**: the list of **ordinary arguments** such as quantities, values to write, TTL durations, or business codes.

Separating these two groups does more than keep code clean. It is also **Redis's contract rule**: every key a script or function accesses must be passed through the key input list, rather than constructing key names via string concatenation, inferring them from values stored in Redis, or reading key names from `ARGV`. This is necessary to control routing, permissions, and correctness in a cluster environment.

**After this lesson, you should be able to:**

1. Call `EVAL`/`EVALSHA` with the exact `numkeys` and access `KEYS[1]`, `ARGV[1]` in Lua.
2. Distinguish key names, field names, payload data, and derived keys; declare **every key touched**.
3. Understand how hash slots affect Redis Cluster and name keys with hash tags matching the transaction boundary.
4. Use `redis.call`/`redis.pcall`, perform type conversions, validate inputs, and handle errors intentionally.
5. Write examples for atomic read/write, idempotency, and Functions using the `keys, args` pair.
6. Pass keys/arguments from Java Spring Data Redis, verify atomicity, enforce performance bounds, and avoid common mistakes.

## 1. How Is a Redis Lua Script Different from Separate Redis Commands?

Consider the requirement "deduct inventory only if enough stock remains":

```text
GET stock:sku42
if stock >= requested:
    DECRBY stock:sku42 requested
```

If a Java application sends `GET` and then `DECRBY` as **two independent requests**, two workers can both see sufficient stock and both deduct. Notably, a client-side `GET` does not lock the key.

A Lua script moves the decision onto Redis:

```lua
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])

if not quantity or quantity <= 0 or quantity ~= math.floor(quantity) then
    return redis.error_reply('ERR invalid quantity')
end
if current < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Redis executes the script as a unit relative to other commands on the primary: another client **cannot interleave between** the script's `GET` and `DECRBY`. However, scripts **do not automatically roll back if an error happens after a write**, and the `current` check must match real data semantics.

Note that this is an example for understanding `KEYS/ARGV` and does not yet include integer bounds, ACLs, missing-key states, lost-reply retries, or idempotency. Later sections build a stricter version.

## 2. EVAL: The Client Specifies Which Arguments Are Keys vs. Values

Syntax:

```text
EVAL script numkeys [key [key ...]] [arg [arg ...]]
```

Components:

| Component | Example | Meaning |
| --- | --- | --- |
| `script` | `"return redis.call('GET', KEYS[1])"` | Lua source code |
| `numkeys` | `1` or `2` | Number of **key** names immediately following |
| `key ...` | `stock:{sku42}` | Redis keys that the script will read/write |
| `arg ...` | `"3"`, `"3600"` | Data parameters, **not** key names |

Single-key example:

```bash
redis-cli SET lab:lua:003:greeting hello
redis-cli EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:003:greeting
```

Returns `"hello"`. The `1` is **`numkeys`**, not a Redis key index or result count.

### 2.1. numkeys Determines How Redis Splits Input Arguments

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], ARGV[1]}" 1 lab:lua:003:counter 10
```

Inside Lua:

```text
KEYS[1] = "lab:lua:003:counter"
ARGV[1] = "10"
#KEYS   = 1
#ARGV   = 1
```

With **the exact same tokens after the script** but `numkeys=0`, the string `"lab:lua:003:counter"` becomes `ARGV[1]` instead of `KEYS[1]`. Thus argument order matters greatly: Redis does not guess which strings "look like keys."

### 2.2. Calling with Two Keys and Three Arguments

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], KEYS[2], ARGV[1], ARGV[2], ARGV[3]}" 2 lab:lua:003:source lab:lua:003:dest 42 true 600
```

Redis passes:

| Lua expression | Value |
| --- | --- |
| `KEYS[1]` | `lab:lua:003:source` |
| `KEYS[2]` | `lab:lua:003:dest` |
| `ARGV[1]` | `"42"` |
| `ARGV[2]` | `"true"` |
| `ARGV[3]` | `"600"` |

`ARGV[2]` is the **string `"true"`**, not the Lua boolean `true`. Likewise, `ARGV[1]` is the string `"42"`, not an integer type. Type conversion and validation are the script's responsibility.

## 3. KEYS and ARGV Are 1-Based Lua Arrays

Redis provides two Lua tables:

```lua
local firstKey = KEYS[1]
local secondKey = KEYS[2]
local amount = ARGV[1]
```

**Lua uses 1-based indexing**, not 0-based like Java arrays/lists. When passing two keys, `KEYS[0]` does not represent the first key.

If a script expects two keys but the client only declares one, `KEYS[2]` will not hold a valid value. Passing it straight to `redis.call` typically raises an argument error rather than picking a default key.

### 3.1. Validating Input Counts Before Operating

```lua
if #KEYS ~= 2 then
    return redis.error_reply('ERR expected exactly 2 keys')
end
if #ARGV ~= 3 then
    return redis.error_reply('ERR expected exactly 3 arguments')
end

local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local quantityText = ARGV[1]
local requestId = ARGV[2]
local ttlText = ARGV[3]
```

These checks give clear errors before writing. Still, `#KEYS == 2` does not verify that the two keys share a hash slot or that the caller has permission to access them.

### 3.2. Is a Redis Key a Special Lua Variable?

No. A Redis key is simply a **byte string identifying data**:

```text
KEYS[1] = "lab:lua:003:stock:{tenant42:sku42}"
```

`KEYS[1]` is just the key name. Redis does not turn segments like `stock`, `tenant42`, and `sku42` into application metadata. Naming conventions, tenant isolation, versioning, and ACLs must be designed at the implementation layer.

## 4. The Most Important Rule: Every Accessed Key Must Be Declared via KEYS

**Redis scripting rule:** all key names accessed by a script must be passed **explicitly** as key arguments. Do not construct new keys programmatically inside the script or read a key name from stored data and then access that discovered key.

### 4.1. Good Example: Both Keys Appear in numkeys

```lua
-- Client passes:
-- KEYS[1] = user:{42}:profile
-- KEYS[2] = user:{42}:last-login
-- ARGV[1] = "2026-11-29T01:00:00Z"
redis.call('HSET', KEYS[1], 'lastLogin', ARGV[1])
redis.call('SET', KEYS[2], ARGV[1])
return 1
```

Illustrative call:

```text
EVAL <lua-source> 2 user:{42}:profile user:{42}:last-login 2026-11-29T01:00:00Z
```

Here **both keys are declared upfront by the client**, while the timestamp sits in `ARGV`. We do not derive the second key name by string concatenation from the first key inside Lua.

### 4.2. Bad Example: Concatenating Key Names Inside the Script

```lua
-- AVOID:
local userId = ARGV[1]
local profileKey = 'user:' .. userId .. ':profile'
return redis.call('HGETALL', profileKey)
```

Even if this happens to run on standalone Redis, it **violates the input-key declaration rule**, breaking Redis Cluster routing, ACL/key-access policies, and auditability. Key names must be computed client-side and supplied in the key list:

```lua
-- CORRECT:
return redis.call('HGETALL', KEYS[1])
```

### 4.3. Bad Example: Placing Key Names in ARGV

```lua
-- AVOID:
local target = ARGV[1]
return redis.call('GET', target)
```

`ARGV` is not where Redis keys are declared. If `ARGV[1]` is used as a key, Redis Cluster and clients cannot tell which keys participate in routing and same-slot validation. Move `target` to `KEYS[1]`.

### 4.4. Bad Example: Accessing a Key Name Read from Redis Data

```lua
-- AVOID:
local nextKey = redis.call('GET', KEYS[1])
return redis.call('GET', nextKey)
```

Even though `KEYS[1]` was declared, `nextKey` read from Redis **does not become a declared key**. Change the design: have the client identify the keys to read, or store fields under a single declared key structure.

### 4.5. Conditionally Accessed Keys

If a script has two branches:

```lua
if ARGV[1] == 'profile' then
    return redis.call('GET', KEYS[1])
else
    return redis.call('GET', KEYS[2])
end
```

The client should pass **all keys that the logic may touch** and set `numkeys` according to the script contract. Do not dynamically build a key in the `else` branch from `ARGV` to skip declaring it upfront.

## 5. Key Names, Fields, and Values Are Three Different Concepts

Hash example:

```text
HSET user:{42}:profile displayName "An" locale "vi"
```

In this command:

- `user:{42}:profile` is the **Redis key**.
- `displayName` and `locale` are **field names inside the Hash**, not independent Redis keys.
- `"An"` and `"vi"` are **field values**.

Therefore, inside Lua:

```lua
-- KEYS[1] = "user:{42}:profile"
-- ARGV[1] = "displayName"
-- ARGV[2] = "An"
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
return redis.call('HGET', KEYS[1], ARGV[1])
```

Passing **Hash field names in `ARGV` is valid** because fields are not Redis keys. The same rule applies to Set members, Sorted Set members and scores, Stream fields/values, TTLs, and quantities: they are **data arguments**, not keys.

### 5.1. Classification Table for Common Commands

| Command in script | Redis keys for KEYS | Data typically in ARGV |
| --- | --- | --- |
| `GET k` | `k` | None needed |
| `SET k value EX ttl` | `k` | `value`, `ttl` |
| `HSET k field value` | `k` | `field`, `value` |
| `SADD k member` | `k` | `member` |
| `ZADD k score member` | `k` | `score`, `member` |
| `XADD k * field value` | `k` | `field`, `value` |
| `MGET k1 k2` | `k1`, `k2` | None needed |
| `RENAME old new` | `old`, `new` | None needed |
| `EXPIRE k seconds` | `k` | `seconds` |

Do not put a string in `KEYS` merely because it "looks like an ID" (such as `orderId=42`). Only arguments **treated as key names by Redis commands** belong in `KEYS`.

## 6. Accessing Keys with redis.call and redis.pcall

In Redis Lua, the two standard APIs are:

```lua
redis.call('GET', KEYS[1])
redis.pcall('GET', KEYS[1])
```

Difference:

- `redis.call`: if the Redis command errors, an error is raised from the script and normally aborts execution at that point.
- `redis.pcall`: returns an error reply object so Lua can inspect and handle it **without necessarily aborting immediately**.

Intentional error-handling example:

```lua
local result = redis.pcall('GET', KEYS[1])
if type(result) == 'table' and result.err then
    return redis.error_reply('ERR input key cannot be read as a string')
end
return result
```

When a key holds a Hash instead of a String, `GET` returns `WRONGTYPE`. Using `pcall` does not fix the data type; it simply lets the script **choose the response and branch**.

### 6.1. Errors After a Write Can Still Leave Partial Changes

```lua
redis.call('SET', KEYS[1], 'done')
redis.call('LPUSH', KEYS[1], 'unexpected-list-item')
return 1
```

The first command wrote a String; the second fails with `WRONGTYPE`. **Do not assume** Redis rolls back `SET` when the script errors. Atomicity in the sense of no other client commands interleaving **does not mean SQL-style transactional rollback**. Perform all checkable validations **before the first write** and keep the logic simple.

### 6.2. Avoid Swallowing Errors Indiscriminately

`redis.pcall` should not be used to ignore every error and return `OK`. Errors like `NOPERM`, out-of-memory, `WRONGTYPE`, or routing failures must be logged, handled, and alerted appropriately. If a script continues after an error, ensure data invariants still hold.

## 7. ARGV Values Are Strings/Bytes: Validate Before Writing

Even when a Java client passes numbers, Redis delivers arguments to scripts as byte strings. Convert types before arithmetic:

```lua
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply('ERR quantity must be a positive integer')
end

local ttl = tonumber(ARGV[2])
if not ttl or ttl ~= math.floor(ttl) or ttl < 1 or ttl > 86400 then
    return redis.error_reply('ERR ttl must be within 1..86400 seconds')
end
```

In addition:

- Strings `"false"` or `"true"` are still **Lua strings with truthiness = true**; for booleans, compare explicitly like `ARGV[1] == 'true'`.
- `tonumber` returns `nil` if the string is not numeric; check it before `INCRBY`/`DECRBY`.
- Lua 5.1 in Redis uses Lua numbers with precision limits; **avoid doing arithmetic on huge integers** and assuming no rounding occurs. Redis commands have their own integer limits.
- Client strings can contain special bytes; avoid logging raw tokens/PII and never decode binary embeddings as UTF-8 text.
- Never let `redis.call` expressions receive an unexpected `nil` argument.

### 7.1. Example: SET with TTL from ARGV

```bash
redis-cli EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])" 1 lab:lua:003:notice active 60
redis-cli GET lab:lua:003:notice
redis-cli TTL lab:lua:003:notice
```

`KEYS[1]` is the key name; `ARGV[1]` is `"active"` and `ARGV[2]` is `"60"`. This is the proper way to pass a TTL without inventing a dummy key.

## 8. Redis Cluster: All Keys Must Share a Hash Slot per Script Constraints

Redis Cluster shards data by the **hash slot** of each Redis key. Multi-key `EVAL`/`EVALSHA`/`FCALL` calls must obey Cluster key constraints—typically **the same hash slot**. If keys belong to different slots, Redis may return `CROSSSLOT` or invalid key-access errors in cluster mode.

Two arbitrary key names:

```text
stock:tenant42:sku42
reservation:tenant42:req123
```

are not guaranteed to share a hash slot. You can place a **hash tag** inside curly braces:

```text
stock:{tenant42:sku42}
reservation:{tenant42:sku42}:req123
```

Both keys use the exact substring `{tenant42:sku42}` to compute their hash slot. Thus a script can check inventory and record a reservation on the single primary owning that slot.

### 8.1. Checking Slots in Redis Cluster

```bash
redis-cli CLUSTER KEYSLOT 'stock:{tenant42:sku42}'
redis-cli CLUSTER KEYSLOT 'reservation:{tenant42:sku42}:req123'
```

When connected to a Redis Cluster supporting the command, both results must match. On standalone Redis or certain managed proxies, `CLUSTER KEYSLOT` may be rejected or meaningless depending on configuration. Do not treat such an error as proof that the script lacks `KEYS`.

### 8.2. Hash Tag Trade-Offs

Do not collapse an entire tenant into one tag `{tenant42}` if transactions are only needed per SKU: placing all keys in one slot can concentrate load onto a single primary. Scope the tag to **the unit needing atomicity**, such as `{tenant42:sku42}`.

| Need | Same-slot keys? | Design |
| --- | --- | --- |
| Script reading/writing a single inventory key | Naturally one key | `stock:{tenant42:sku42}` |
| Script updating inventory and reservation for one SKU | Must share slot | Tag `{tenant42:sku42}` on both |
| Script transferring between two SKUs in different slots | Cannot use a standard multi-slot script | Use a different coordination workflow |
| Independent reads of two keys not needing atomicity | No need to force into one script | Separate requests or different schema |

**Important:** a cluster-aware Java client **does not make a cross-slot transaction/script valid**. Routing relies on the declared input keys—one major reason Redis requires full key declaration.

## 9. Wrong vs. Right Examples When Creating Multiple Keys

Suppose an application creates an order reservation. Instead of letting Lua compute the key from the order ID:

```lua
-- WRONG ACCORDING TO KEY DECLARATION RULES:
local reservationKey = 'reservation:' .. ARGV[1]
redis.call('SET', reservationKey, 'pending')
return 1
```

Build the key in Java or the client layer:

```text
requestId = "req123"
reservationKey = "reservation:{tenant42:sku42}:req123"
EVAL <script> 2 stock:{tenant42:sku42} reservation:{tenant42:sku42}:req123 2 req123
```

The script operates only on `KEYS[1]` and `KEYS[2]`:

```lua
local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local quantity = tonumber(ARGV[1])
local requestId = ARGV[2]

-- ... validate and process per business rules ...
```

**Building key names client-side** does not automatically protect against key injection or tenant escape. The client must still validate tenant, `requestId`, format, and permissions; derive tenant only from an authenticated context, never straight from untrusted input.

## 10. Complete Example: Reserving Inventory with Duplicate Prevention

Problem: a worker needs to **deduct stock** and **record a reservation** at most once within a time window:

- `KEYS[1]`: key holding current stock count.
- `KEYS[2]`: key marking that the request has already reserved stock.
- `ARGV[1]`: quantity to reserve.
- `ARGV[2]`: request ID stored in the reservation.
- `ARGV[3]`: reservation marker TTL in seconds.

### 10.1. Illustrative Script (Redis Lua)

```lua
-- KEYS[1] = stock:{tenant42:sku42}
-- KEYS[2] = reservation:{tenant42:sku42}:req123
-- ARGV[1] = quantity, ARGV[2] = requestId, ARGV[3] = ttlSeconds
if #KEYS ~= 2 or #ARGV ~= 3 then
    return redis.error_reply('ERR expected 2 keys and 3 arguments')
end

local quantity = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if not quantity or quantity <= 0 or quantity ~= math.floor(quantity)
    or quantity > 1000000 then
    return redis.error_reply('ERR invalid quantity')
end
if not ttl or ttl < 1 or ttl > 86400 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid ttl')
end
if not ARGV[2] or ARGV[2] == '' then
    return redis.error_reply('ERR requestId required')
end
if KEYS[1] == KEYS[2] then
    return redis.error_reply('ERR stock and reservation keys must differ')
end

-- Request ID already recorded: do not deduct stock again.
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 2
end

local rawStock = redis.call('GET', KEYS[1])
if not rawStock then
    return -1 -- stock key missing; do not initialize to 0
end
local stock = tonumber(rawStock)
if not stock or stock ~= math.floor(stock) or stock < 0 then
    return redis.error_reply('ERR invalid stock')
end
if stock < quantity then
    return 0
end

redis.call('DECRBY', KEYS[1], quantity)
redis.call('SET', KEYS[2], ARGV[2], 'EX', ttl)
return 1
```

Response convention:

| Result | Meaning |
| ---: | --- |
| `1` | Deducted stock and created reservation |
| `2` | Reservation key already exists; did not deduct again |
| `0` | Insufficient stock |
| `-1` | Stock key missing |
| Redis error | Invalid input or source data, or Redis error |

Because Redis executes the script without other clients interleaving, two workers using **the same reservation key** cannot both pass the `EXISTS=0` check without an intervening delete or expiration.

**Important limitations:** this script demonstrates the `KEYS/ARGV` contract, **not a complete production ordering system**:

- The reservation TTL bounds **the deduplication window**. Once the key expires, resending the same request ID can deduct stock again.
- When a reservation already exists, the script returns `2` without **verifying the prior request's quantity/subject**; production must store and compare detailed idempotency metadata.
- If `SET` on the reservation key fails after `DECRBY` ran (e.g., resource/system limit error), Redis does not auto-rollback `DECRBY`.
- `DECRBY` accepts Redis integers with its own bounds; verify the integer range of stock/quantity and avoid imprecise Lua arithmetic on huge numbers.
- Durability via RDB/AOF, replication, failover, and order recovery must be designed alongside the authoritative database/source of truth.

### 10.2. Setup and Verification in the Lab

**Initialize stock** in a test Redis environment:

```bash
redis-cli DEL 'stock:{tenant42:sku42}' 'reservation:{tenant42:sku42}:req123'
redis-cli SET 'stock:{tenant42:sku42}' 10
```

Because the script is long, an easy way to run it is saving the Lua code to a file **in your private lab environment** and running:

```bash
# Example redis-cli syntax; reserve.lua is a lab file created by the learner.
redis-cli --eval reserve.lua 'stock:{tenant42:sku42}' 'reservation:{tenant42:sku42}:req123' , 3 req123 3600
```

**Meaning of `redis-cli --eval` syntax:** arguments **before the comma `,`** are keys, and arguments **after the comma** are `ARGV`. Do not pass a comma as part of a key value.

Expected with stock=10:

1. First run returns `1`, stock drops to `7`, and reservation is created with a TTL.
2. Second run with the same request/key returns `2`, stock remains `7`.
3. If you delete the reservation key in the lab and request quantity=8 when stock=7, it returns `0` and stock is unchanged.

If you prefer not to create a script file, send the Lua code via a client API or use `EVAL` with the full text following `EVAL script numkeys ...`. This guide does not require creating extra files in the module workspace.

## 11. Why Not Use Redis KEYS/SCAN to Discover Keys Inside a Script?

An error-prone pattern:

```lua
-- AVOID:
local allKeys = redis.call('KEYS', 'user:*')
for _, k in ipairs(allKeys) do
    redis.call('GET', k)
end
```

Problems:

1. The script accesses **keys not declared** via input `KEYS`.
2. In Redis Cluster, matching keys may live across multiple slots/primaries; a script cannot arbitrarily hop across nodes.
3. `KEYS` can scan a huge number of keys; calling it inside a script blocks Redis for a long time.
4. Even `SCAN` does not remove the key-declaration rule, and looping inside a script still monopolizes the event loop.
5. When the keyspace mutates or TTLs expire, the script does not provide the "global system snapshot" the application expects.

**Better alternatives:** build the key list client-side (if small and known), organize data under a single declared key using Sets/Hashes, or split the problem into independent operations coordinated outside the script.

## 12. What Types Does redis.call Receive?

Redis uses Lua 5.1 for Lua scripts/functions. `KEYS`/`ARGV` are supplied by Redis, and command results are mapped to Lua types.

Example:

```lua
local result = redis.call('GET', KEYS[1])
if result == false then
    return 'NOT_FOUND'
end
return result
```

Under default reply rules, `GET` on a missing key is represented as `false` in Lua; **do not** assume every client/library or RESP mode produces an identical Java type. In Java, verify how your library decodes `EVAL`/`FCALL` replies.

### 12.1. Lua Numbers and Type Conversion When Sending Commands

```lua
local n = tonumber(ARGV[1])
if not n or n ~= math.floor(n) then
    return redis.error_reply('ERR integer required')
end
return redis.call('INCRBY', KEYS[1], n)
```

Do not use Lua to add huge integers (beyond exact `number` precision) and send them back to Redis. Many core Redis commands support 64-bit signed integers, whereas passing numbers through Lua can lose precision if not designed carefully.

### 12.2. Flags and Strings Should Follow Clear Conventions

```lua
local enabled = (ARGV[1] == 'true')
if enabled then
    return redis.call('SET', KEYS[1], 'enabled')
end
return redis.call('SET', KEYS[1], 'disabled')
```

Do not write `if ARGV[1] then ...` expecting `"false"` to be falsy, because non-empty strings in Lua are truthy. For enum inputs, whitelist allowed values.

### 12.3. Do Not Rely on Key Expiration Ordering and TTL Implicitly

Keys may not exist yet or may have expired. Define clearly:

- Does `GET` on a missing key mean default 0, a business error, or creating the key?
- Should a key's TTL change when the script calls `SET` without `KEEPTTL`?
- Overwriting a key that has a TTL with `SET` can alter or remove its deadline depending on command options.
- When a script deducts stock and creates a reservation, the keys share a hash slot but have **different TTLs**; expiration of the reservation key does not automatically "restock."

These rules govern correctness of caching/ordering, not just passing `KEYS`/`ARGV` properly.

## 13. Redis Functions: Same Principles, Different Input Signature

Redis Functions (since Redis 7.0) register Lua functions inside a server-managed library, invoked via `FCALL`/`FCALL_RO`. Instead of sending **the full script text** like `EVAL`, clients call **the function name**.

Syntax:

```text
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
```

In a Lua function registered with `redis.register_function`, the handler receives **two parameters `keys` and `args`**, rather than relying on `EVAL`'s global `KEYS`/`ARGV` tables:

```lua
#!lua name=stocklib

redis.register_function('stock_take_if_enough', function(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply('ERR expected 1 key and 1 argument')
    end

    local quantity = tonumber(args[1])
    if not quantity or quantity <= 0
        or quantity ~= math.floor(quantity) then
        return redis.error_reply('ERR invalid quantity')
    end

    local raw = redis.call('GET', keys[1])
    if not raw then
        return 0
    end
    local stock = tonumber(raw)
    if not stock or stock < quantity then
        return 0
    end

    redis.call('DECRBY', keys[1], quantity)
    return 1
end)
```

In this snippet:

- `keys[1]` plays the role of `KEYS[1]` in `EVAL`.
- `args[1]` plays the role of `ARGV[1]` in `EVAL`.
- `FCALL` still requires declaring `numkeys` and placing keys before args.
- Do not concatenate key names from `args`, and do not access keys discovered from Redis data.

Once library `stocklib` is loaded on the server, invoke:

```bash
redis-cli SET 'stock:{tenant42:sku42}' 8
redis-cli FCALL stock_take_if_enough 1 'stock:{tenant42:sku42}' 3
redis-cli GET 'stock:{tenant42:sku42}'
```

Expected result is `1` and stock drops from 8 to 5. In practice, load the library via `FUNCTION LOAD` in your deployment pipeline (with appropriate permissions); **calling `FCALL` alone does not create the function**.

### 13.1. Comparing EVAL and Functions

| Criterion | Lua script via EVAL/EVALSHA | Redis Functions |
| --- | --- | --- |
| How logic is supplied | Lua code or script SHA | Registered function/library |
| Client call | `EVAL` / `EVALSHA` | `FCALL` / `FCALL_RO` |
| Key/value inputs | `KEYS` and `ARGV` | Handler parameters `keys` and `args` |
| Key count parameter | `numkeys` | `numkeys` |
| Key declaration rule | Every accessed key must be declared | **Same rule** |
| Deployment lifecycle | Script cache may be evicted/flushed | Libraries/functions managed via Functions commands |
| Version dependency | `EVAL`/`EVALSHA` available in older Redis | Redis 7.0+ |

Do not call `FCALL_RO` on a writing function just to "go faster." Read-only functions must be declared/flagged per Redis Functions rules and must not execute write commands.

## 14. EVALSHA, SCRIPT LOAD, NOSCRIPT, and Script Lifecycle

When calling `EVAL` with Lua code, Redis may cache the script body and use its SHA1 as an identifier. Clients can use:

```text
SCRIPT LOAD script
EVALSHA sha1 numkeys [key ...] [arg ...]
```

Short example:

```bash
redis-cli SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

This returns a SHA1. The client can pass this SHA to `EVALSHA` with **keys and args in the exact order**, conceptually:

```text
EVALSHA <sha1-returned-by-SCRIPT-LOAD> 1 lab:lua:003:greeting
```

If the server lacks that script SHA in cache (due to restart, failover, flush, or cache eviction), `EVALSHA` returns `NOSCRIPT`. Applications must **reload or fall back to `EVAL`** in a controlled way.

**What stays the same:** replacing `EVAL` with `EVALSHA` **does not change** `numkeys`, `KEYS/ARGV` splitting, hash slots, ACLs, atomicity, or error handling. The SHA identifies **the source code**, not a transaction ID or key ID.

In newer Redis versions, the cache can evict scripts created by `EVAL`; do not treat the script cache as permanent storage or assume it survives failover. Redis Functions have a separate deployment lifecycle suited for server-managed code.

## 15. Access Control, ACLs, and Why Scripts Cannot Bypass Permissions

Putting logic inside Lua does not grant permission to access forbidden keys or commands. Redis ACLs, key patterns, scripting settings, and endpoint policies can restrict what an application account may run.

For example, an application may only be permitted to read/write keys matching:

```text
stock:{tenant42:sku42}
reservation:{tenant42:sku42}:*
```

Never accept `KEYS[1]`/`KEYS[2]` straight from an unauthenticated HTTP request and forward them to `EVAL`. The backend must authenticate the tenant, validate the SKU and request ID, and construct keys within an intentional namespace.

### 15.1. Diagnosing Common Errors

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ERR wrong number of arguments` | Wrong `numkeys` or Redis command syntax | Check key count and arguments |
| Script reports `expected 2 keys` | Client passed too few/many keys | Align API contract |
| `CROSSSLOT` | Keys reside in multiple hash slots | Redesign hash tags / transaction scope |
| `NOPERM` | ACL denies command or key access | Grant least-privilege scope; do not bypass |
| `NOSCRIPT` | `EVALSHA` with SHA absent on connected server | `SCRIPT LOAD`/`EVAL` fallback per policy |
| `WRONGTYPE` | Incompatible Redis key type | Inspect `TYPE`, schema/namespace |
| `ERR invalid quantity` | Invalid `ARGV` input per script | Validate client-side and server-side |
| Timeout after sending `EVAL`/`FCALL` | Unclear whether script executed | Reconcile/use idempotency; avoid blind retries |
| Slow script execution | Large loop / key scan / heavy logic | Reduce work, batch externally |

**Note on ACLs:** exact behavior depends on Redis version and how the client invokes scripts/functions, so security must be tested **with the actual service account** used by the app, not just an admin account in a lab.

## 16. Atomicity, the Redis Event Loop, and Performance Bounds

Redis runs scripts/Functions so that commands from other clients do not interleave during execution on a primary. That provides huge benefits for "check-then-write" operations, but it is also why **a long script can slow down Redis**.

Key principles:

1. Never call `KEYS *`, run infinite loops, or iterate over millions of elements inside a script.
2. Do not design network I/O, HTTP calls, or file access inside Redis Lua; the scripting runtime is sandboxed and not a general application environment.
3. Precompute payloads and conditions in Java wherever possible, keeping only **what must be atomic** in Lua.
4. Validate key/arg counts and data types **before any writes**.
5. Set timeouts/script limits and monitor p95/p99 latency; do not "fix" a slow script by raising client timeouts indefinitely.
6. If a script contains multiple writes that might fail midway, do not treat `redis.call`/`pcall` as a rollback mechanism.
7. Break long workflows into stateful steps with idempotency and a durable data store.

### 16.1. Does a Script Guarantee Durability?

**No.** A successful `EVAL`/`FCALL` reply does not prove the data has been fsynced to AOF or replicated to every replica. RDB/AOF, replication, failover, disconnect windows, and consistency with external databases still require explicit design.

In the reservation example: if the Redis primary deducted stock but Java timed out before reading the reply, Java **cannot deduce** that the operation did not occur. Use `requestId` and idempotent state storage to reconcile.

### 16.2. Do Not Mix Multiple External Transactions

Redis Lua cannot roll back a committed SQL transaction, nor keep two-way synchronization with Kafka/HTTP APIs. When business workflows must synchronize Redis with other systems, consider transactional outbox/inbox, idempotency, and compensating mechanisms.

## 17. Java Spring Data Redis: Passing KEYS and ARGV in Position

Spring Data Redis supports running scripts via `RedisTemplate`/`StringRedisTemplate` and `RedisScript`. The sample below uses `DefaultRedisScript<Long>` to retrieve an integer result from a simple script.

```java
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class StockService {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> takeIfEnough;

    public StockService(StringRedisTemplate redis) {
        this.redis = redis;
        this.takeIfEnough = new DefaultRedisScript<>();
        this.takeIfEnough.setScriptText(
            "local qty = tonumber(ARGV[1]); " +
            "if not qty or qty <= 0 or qty ~= math.floor(qty) " +
            "or qty > 1000000 then " +
            "return redis.error_reply('ERR invalid quantity'); end; " +
            "local stock = tonumber(redis.call('GET', KEYS[1]) or '0'); " +
            "if not stock or stock < qty then return 0; end; " +
            "redis.call('DECRBY', KEYS[1], qty); " +
            "return 1"
        );
        this.takeIfEnough.setResultType(Long.class);
    }

    public boolean take(String tenant, String sku, long quantity) {
        if (quantity < 1 || quantity > 1_000_000L) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        // tenant and sku must come from an authenticated/validated context.
        String key = "stock:{" + tenant + ":" + sku + "}";
        Long result = redis.execute(
            takeIfEnough,
            List.of(key),               // KEYS[1]
            Long.toString(quantity)     // ARGV[1]
        );
        if (result == null) {
            throw new IllegalStateException("No script result");
        }
        return result == 1L;
    }
}
```

**Explanation:**

- `List.of(key)` is the **key** list; Spring Data Redis maps it to `numkeys` and key arguments.
- `Long.toString(quantity)` is an **`ARGV` value**, not a Redis key.
- `setResultType(Long.class)` tells the library to decode a numeric reply.
- `redis.execute(...)` may use `EVALSHA` with `EVAL` fallback depending on the client/script executor implementation; do not hardcode an assumption that "the SHA is always cached."
- This Java example decrements one key and returns `true/false` without building reservation/idempotency; add dedicated handling for post-script errors and retries.

**Version check:** Spring Data Redis overloads and generics can vary. Verify samples against your project's serializers, Lettuce/Jedis driver, Redis Cluster environment, and library version. Inside pipelines or transactions, immediate return values may differ from synchronous calls.

### 17.1. Passing Multiple Keys in Java

For the two-key script in Section 10:

```java
String tag = tenant + ":" + sku; // validated values
String stockKey = "stock:{" + tag + "}";
String reservationKey = "reservation:{" + tag + "}:" + requestId;

List<String> keys = List.of(stockKey, reservationKey);

Long result = stringRedisTemplate.execute(
    reservationScript,
    keys,                            // KEYS[1], KEYS[2]
    Long.toString(quantity),         // ARGV[1]
    requestId,                       // ARGV[2]
    Long.toString(ttlSeconds)        // ARGV[3]
);
```

`reservationScript` and `stringRedisTemplate` are application-configured instances. The ordering of `keys` **must match the script contract**: swapping two keys can deduct a reservation key or fail, and no static type system knows the meaning of `KEYS[1]`.

### 17.2. Do Not Put Sensitive Data into Arbitrary Key Names

Key names can surface in metrics, logs, monitoring, ACL patterns, and admin tools. Including emails or phone numbers can accidentally expose PII. Use normalized technical identifiers and avoid logging secret `ARGV` payloads on errors.

## 18. Designing an API with a Clear KEYS/ARGV Contract

A production script should be documented like a function API:

| Component | Name | Type | Rule |
| --- | --- | --- | --- |
| `KEYS[1]` | `stockKey` | Redis String key | Existing key holding integer stock |
| `KEYS[2]` | `reservationKey` | Redis String key | Same slot as stock, unique per request |
| `ARGV[1]` | `quantity` | Positive integer | 1..1,000,000 in the example |
| `ARGV[2]` | `requestId` | Non-empty string | Backend-managed idempotency key |
| `ARGV[3]` | `ttlSeconds` | Positive integer | 1..86,400 in the example |
| `return` | `status` | Integer | 1 success, 2 already, 0 insufficient, -1 missing |

### 18.1. Versioning Scripts and Contracts

When changing key order or adding arguments, version the contract alongside client code:

```text
reserveStockV1:
  KEYS[1] = stock
  KEYS[2] = reservation
  ARGV[1] = quantity
  ARGV[2] = requestId
  ARGV[3] = ttl

reserveStockV2:
  ...
```

Do not arbitrarily update the server script before the Java client, because old and new pods coexist during rolling deployments. Redis Functions also require managing library/function names and upgrade compatibility.

### 18.2. When Should You Use Lua?

| Need | Choice |
| --- | --- |
| Increment a counter | Direct `INCR`/`INCRBY` |
| Write a key only if absent | Direct `SET key value NX` |
| Set value with atomic TTL | Direct `SET key value EX seconds` |
| Check condition on one key then mutate it | Lua/Function or specialized core command |
| Check and mutate multiple same-slot keys | Lua/Function with error controls and bounds |
| Transaction across different slots or multiple systems | Not a single Lua script; coordination architecture |
| Multi-minute workflow | State machine/queue/saga; do not keep a script running |

**Rule of thumb:** if Redis already provides a single atomic command that meets the requirement, usually prefer it over writing a longer script that is harder to test and consumes Redis event-loop time.

## 19. KEYS/ARGV Practice Lab (Test Redis Only)

The lab uses the `lab:lua:003:` prefix; run only on an authorized test Redis instance. `DEL` commands only clean up lab keys created by these exercises.

### Exercise A — Inspecting KEYS and ARGV

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], ARGV[1]}" 1 lab:lua:003:k1 hello
redis-cli EVAL "return {#KEYS, #ARGV, ARGV[1], ARGV[2]}" 0 lab:lua:003:k1 hello
```

Explain why `lab:lua:003:k1` is `KEYS[1]` in the first command but `ARGV[1]` in the second.

### Exercise B — GET via KEYS

```bash
redis-cli SET lab:lua:003:message "hello redis"
redis-cli EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:003:message
```

Change `numkeys=0` while keeping `KEYS[1]` in Lua; observe the error and explain the proper fix without putting the key into `ARGV` to use as a key.

### Exercise C — HSET with Field/Value in ARGV

```bash
redis-cli DEL lab:lua:003:profile
redis-cli EVAL "redis.call('HSET', KEYS[1], ARGV[1], ARGV[2]); return redis.call('HGET', KEYS[1], ARGV[1])" 1 lab:lua:003:profile displayName Lan
redis-cli HGETALL lab:lua:003:profile
```

There is only **one Redis key**, `profile`. `displayName` is a Hash field name and does not need to be declared as a key.

### Exercise D — SET with EX via ARGV

```bash
redis-cli EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])" 1 lab:lua:003:ttl-key active 30
redis-cli GET lab:lua:003:ttl-key
redis-cli TTL lab:lua:003:ttl-key
```

Explain why `30` is `ARGV[2]`, not a second Redis key.

### Exercise E — Checking Whether Two Keys Share a Slot

On Redis Cluster:

```bash
redis-cli CLUSTER KEYSLOT 'stock:{tenant42:sku42}'
redis-cli CLUSTER KEYSLOT 'reservation:{tenant42:sku42}:req123'
```

Compare with two keys lacking hash tags. Explain why listing both keys in `KEYS` is **still insufficient** if they fall in different slots.

### Exercise F — Inventory Check Script

```bash
redis-cli SET lab:lua:003:stock 5
redis-cli EVAL "local n=tonumber(ARGV[1]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid n') end; local v=tonumber(redis.call('GET',KEYS[1]) or '0'); if v<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:lua:003:stock 2
redis-cli GET lab:lua:003:stock
```

Expected: script returns `1`, stock drops to `3`. Call again with `n=4`: script returns `0`, stock stays `3`. Explain how atomicity differs from two client `GET`/`DECRBY` requests.

### Exercise G — Error Handling Before and After Writes

On a lab key:

```bash
redis-cli DEL lab:lua:003:error
redis-cli EVAL "redis.call('SET', KEYS[1], 'written'); return redis.call('LPUSH', KEYS[1], 'x')" 1 lab:lua:003:error
redis-cli GET lab:lua:003:error
```

`LPUSH` fails with `WRONGTYPE`, yet `GET` still sees `written`. Explain why **an atomic script does not auto-rollback on runtime errors**.

### Exercise H — EVALSHA and NOSCRIPT

```bash
redis-cli SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Record the returned SHA. Then run `EVALSHA sha 1 lab:lua:003:message`. Explain why the SHA may disappear from cache after version changes, restarts, or failovers, and why clients need a fallback.

### Exercise I — Reading a Function's keys/args Contract

Assuming library `stocklib` from Section 13 is loaded:

```bash
redis-cli SET 'stock:{tenant42:sku42}' 8
redis-cli FCALL stock_take_if_enough 1 'stock:{tenant42:sku42}' 3
redis-cli GET 'stock:{tenant42:sku42}'
```

Explain why the handler uses `keys[1]`/`args[1]` rather than global `ARGV[1]` from `EVAL`. If the function is not registered yet, calling it returns a "function not found" error; the library must be loaded via an authorized deployment step.

### Exercise J — Cleaning Up Lab Keys

Clean up only the lab keys you created and verify you are on a test environment:

```bash
redis-cli DEL lab:lua:003:greeting lab:lua:003:message lab:lua:003:profile lab:lua:003:notice lab:lua:003:ttl-key lab:lua:003:stock lab:lua:003:error
```

Do not run `SCRIPT FLUSH`, `FUNCTION FLUSH`, `FLUSHDB`, or `FLUSHALL` just to remove a few keys on a shared Redis server: they can impact other applications.

## 20. Common Misunderstandings

| False statement | Correct understanding |
| --- | --- |
| "KEYS is the command listing all Redis keys." | Here `KEYS` is the **Lua input array**, distinct from the `KEYS pattern` command |
| "KEYS[0] is the first key because Java uses 0-based indexing." | Lua uses **1-based** indexing |
| "numkeys is the total number of all arguments." | It only counts **Redis key names** |
| "ARGV[1] can be used directly as a key name." | Redis requires accessed keys to be declared in `KEYS` |
| "Scripts are allowed to concatenate userId to build arbitrary keys." | Do not rely on computed/discovered key names instead of declaration |
| "Hash field names must go into KEYS." | Hash fields are data; they normally belong in `ARGV` |
| "ARGV[1]='false' automatically becomes Lua false." | The string `'false'` is still truthy |
| "ARGV[1]='12' is automatically the number 12." | Must convert and validate explicitly |
| "A script with KEYS[1], KEYS[2] runs cross-slot." | Redis Cluster requires the **same hash slot** |
| "Putting the whole tenant in a hash tag is always good." | Can create a **hot slot** |
| "redis.pcall automatically rolls back errors." | It only lets Lua catch/read the error reply |
| "If a script errors, all earlier writes are undone." | There is no general SQL-style rollback |
| "EVALSHA does not need numkeys." | It still requires `numkeys`, the key list, and args |
| "EVALSHA SHAs are stored durably forever." | Script cache can be lost or evicted |
| "FCALL receives global KEYS/ARGV like EVAL." | Lua Function handlers receive `keys, args` |
| "FCALL_RO works for any function." | Only for properly declared read-only functions |
| "Long scripts do not affect other requests." | Scripts occupy Redis processing time and raise latency |
| "Lua scripts guarantee fsync to every replica." | Durability and replication must be designed separately |
| "A client timeout means the script did not run." | Commit outcome is uncertain |
| "RedisScript in Java automatically authenticates tenants." | Backend must still validate keys, ACLs, and permissions |

## 21. Review Questions and Design Exercises

1. Distinguish `KEYS` and `ARGV` in Redis Lua. Why does Redis require separating them?
2. What numbers will `EVAL "return {#KEYS,#ARGV}" 2 k1 k2 5 6 7` return?
3. Why is `KEYS[0]` not the first Redis key in Lua?
4. When a script runs `HSET key status value`, should Hash field name `status` be passed via `KEYS` or `ARGV`?
5. Write an `EVAL` call taking two keys `counterA`, `counterB` and a number `delta`; how do they map into `KEYS/ARGV`?
6. If a script reads `userId` from `ARGV` and builds `"user:" .. userId`, what can go wrong in Cluster?
7. A script reads `KEYS[1]`, takes its value as the name of another key, and `GET`s that key. Which rule does it violate?
8. Why validate `#KEYS`/`#ARGV` at the start of a script?
9. When does `tonumber(ARGV[1])` return `nil`? What error occurs if you forget to check?
10. A client sends `ARGV[1]="false"`. Why might `if ARGV[1] then ...` take an unexpected branch?
11. Write a `SET key value EX ttl` script: which item goes into `KEYS`, and which values belong in `ARGV`?
12. What makes `stock:{sku42}` and `reservation:{sku42}:r1` share a slot? When should you still verify with `CLUSTER KEYSLOT`?
13. When should you use `redis.call` vs. `redis.pcall`? Why does `pcall` not provide rollback?
14. A Lua script runs `DECRBY stock` and then errors on `SET reservation`. Can you assert that stock was restored?
15. Do `EVAL` and `EVALSHA` differ in how `KEYS/ARGV` are passed? What does `NOSCRIPT` mean?
16. How do Redis Functions receive `keys, args`? Distinguish `FCALL` from `FCALL_RO`.
17. In Java Spring Data Redis, where does `List<String> keys` go and how do you pass `quantity` to become `ARGV[1]`?
18. If a script runs for 30 seconds and blocks Redis, what happens to p99 latency and how should the design be fixed?
19. A client times out after sending an inventory-decrement `EVAL`. Why must it not retry blindly? How does a request ID help?
20. Design a contract for a two-key, three-arg reservation script: specify names, types, validation, TTL, response codes, idempotency, and cluster constraints.
21. If both Redis must be updated and SQL committed, why can't `EVAL` alone guarantee cross-system exactly-once?

**Key takeaway:** In Redis Lua, `EVAL script numkeys key... arg...` partitions inputs into **`KEYS`** and **`ARGV`**; Lua uses **1-based** indexing. **Every Redis key accessed by a script or function must be explicitly declared as a key argument**—never inferred from `ARGV`, concatenated, or read dynamically from stored data. Fields, members, scores, TTLs, and business values are **args** when they are not Redis keys. On Redis Cluster, keys in one atomic call must satisfy the **same hash slot** constraint. `redis.call`/`redis.pcall` do not roll back after errors; validate before writing, keep scripts short, manage idempotency, and verify durability. Redis Functions follow the same principles via `keys, args`, and Java clients must pass keys and parameters per the contract.
