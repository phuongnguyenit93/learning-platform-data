# Cluster-Safe Script Design and Concurrency Testing with Redis

## 1. Context and Objectives

Redis allows running server-side logic via **Lua scripts** or **Redis Functions**. Instead of sending sequential commands from Java, an application can pack conditional checks and mutations over several keys into **a single execution on Redis**. This reduces round trips and eliminates race windows between individual commands.

However, "running inside one script" **does not grant permission to access arbitrary keys across Redis Cluster**, nor does Redis automatically roll back prior writes if a script fails midway. A script that works on standalone Redis can return `CROSSSLOT` on Cluster or corrupt counts when an app retries after a timeout.

This lesson belongs to the **Lua and Functions** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its goal is designing small atomic operations respecting slot boundaries and testing them under concurrent load in Java applications.

After this lesson, you will be able to:

1. Distinguish **script execution atomicity** from rollback transactions and post-failover durability.
2. Structure `KEYS`, `ARGV`, and hash tags to run `EVAL`, `EVALSHA`, and `FCALL` following Redis Cluster rules.
3. Write scripts that validate inputs, data types, and business preconditions **before writing**.
4. Handle retries, idempotency, timeouts, `NOSCRIPT`, `MOVED`, `ASK`, and `TRYAGAIN` appropriately by nature.
5. Choose between Lua scripts and Redis Functions and understand deploying function libraries in Cluster.
6. Design **multi-client concurrency tests** checking invariants rather than inspecting one single call.
7. Bound CPU cost, loops, response sizes, and access permissions for safe operation.

> Scope: core rules follow **standard Redis Open Source Cluster**. Some distributions or managed Redis offerings have distinct capabilities/limits; always verify versions, configuration, and client APIs before deploying.

## 2. Why Use a Script Instead of Separate Commands?

Consider an inventory item with 1 unit remaining. Two concurrent processes want to reserve 1 unit.

```text
                 Client A                 Client B
                    |                        |
                    | GET stock -> 1         |
                    |                        | GET stock -> 1
                    |                        |
                    | SET stock 0            |
                    |                        | SET stock 0
                    v                        v
             Both think the order succeeded
             yet only 1 unit existed.
```

The issue is not that `GET` or `SET` lacks atomicity individually. The **"read → check → write" sequence** leaves a gap where another client's commands interleave.

A Lua script puts the entire sequence into one execution:

```lua
local remaining = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])
if remaining < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

While Redis runs the script, commands from other clients **do not interleave between internal Redis commands**. Once types and inputs are properly validated, only the first client can claim the last unit.

However, this short snippet still lacks validation, duplicate-retry protection, and wrong-type guards. Later sections build a safer version.

### 2.1. Three Concepts Not to Conflate

| Concept | What Redis scripts guarantee | What is NOT automatically guaranteed |
| --- | --- | --- |
| **Atomic execution** | Script commands run back-to-back without other clients interleaving | Operations outside Redis are not atomic |
| **Rollback** | **No** automatic full rollback when a command errors after earlier writes | Does not undo prior writes before an error |
| **Durability** | Mutations are fed into persistence/replication per configuration | Not inherently durable across crashes or failovers |

A script can prevent command interleaving while still **mutating partial data if several writes succeed before an error**. Distinguish this from database transactions supporting full rollback.

### 2.2. When Should You Use Lua/Functions?

Suitable when the operation:

- Touches few keys, all sharing the same slot on Redis Cluster.
- Combines check and write steps as **one atomic decision**.
- Finishes quickly with bounded commands and loops.
- Does not depend on HTTP, external databases, filesystems, or other systems.
- Handles idempotency if commands may be retried.

Unsuitable when:

- Updating arbitrary keys across **multiple hash slots**.
- Running heavy compute or scanning millions of keys in one call.
- Requiring a distributed transaction across PostgreSQL, Kafka, payment gateways, or multiple Redis nodes.
- Expecting the script to perform external side effects and roll back everything on failure.

## 3. Redis Cluster: 16,384 Hash Slots and Key Boundaries

Redis Cluster partitions the keyspace into **16,384 slots**, numbered `0` through `16383`. For ordinary keys, the slot is determined by:

\[
\operatorname{slot}(key)
=
\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

The cluster assigns each slot to a primary. One primary owns many slots, yet **having two keys on the same primary in different slots is not enough** for a multi-key script to be valid.

```text
            Redis Cluster
      +----------+----------+----------+
      | Slot A   | Slot B   | Slot C   |
      +----------+----------+----------+
           |          |          |
           v          v          v
       Primary 1   Primary 1   Primary 2
        key-a        key-b      key-c

      key-a and key-b are currently on the same node
      yet in different hash slots.

      Script needing key-a + key-b:
          DO NOT rely on being on the same node.
```

In standard Redis Cluster, all Redis keys accessed by a script/function must be properly declared and belong to **the same hash slot**. This applies to subcommands invoked via `redis.call` as well.

### 3.1. Hash Tags Place Related Keys Together

A hash tag is the substring inside the first valid `{` and `}` pair in a key name. If non-empty per Redis's first-pair rule, only that substring hashes into the slot calculation.

```text
prod:shop:inventory:{sku42}:available
prod:shop:inventory:{sku42}:reserved
prod:shop:inventory:{sku42}:idem:req-001
                      ^^^^^
                   same tag sku42

=> Same hash slot, eligible for distribution
   so one script can access all three keys.
```

Verify directly:

```redis
CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
```

**Expected:** all three commands return the same slot number. Keys with a different tag like `demo:lua:{sku43}:available` are not guaranteed to share that slot.

### 3.2. Same Prefix Does Not Mean Same Slot

```text
demo:lua:sku42:available
demo:lua:sku42:reserved
```

Without hash tags, Redis hashes **the full key name**, so these two keys can land in different slots.

Conversely:

```text
demo:lua:{sku42}:available
demo:lua:{sku42}:reserved
```

share tag `sku42` and therefore share a slot.

### 3.3. Pick Tags Along the Smallest Atomic Boundary

Do not force **every key of a tenant** into `{tenantA}` merely for occasional transactions. That funnels massive key counts and traffic into **one slot**, risking a hot slot/hot shard.

Group by the smallest entity that genuinely requires atomicity:

| Business operation | Suggested hash tag | Why |
| --- | --- | --- |
| Reserving one SKU | `{sku42}` | Available count, reserved count, and request markers share a slot |
| Updating one order | `{order42}` | State, version, and local outbox share a slot |
| Moving work between two queue Lists | `{queue42}` | Waiting/processing lists using `LMOVE` share a slot |
| Transferring money between arbitrary accounts | No natural shared tag | Needs a different design if accounts cannot be co-located |

A script cannot turn a transfer **between two accounts in different slots** into a distributed transaction merely by running in Lua.

## 4. EVAL, EVALSHA, and Passing KEYS/ARGV

### 4.1. EVAL: Sending Script Source to Run

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

Syntax:

```text
EVAL script numkeys [key ...] [arg ...]
```

- `script`: Lua source code.
- `numkeys`: number of Redis key names declared at the start of the arguments.
- `KEYS[1]`, `KEYS[2]`,...: the declared keys.
- `ARGV[1]`, `ARGV[2]`,...: ordinary arguments such as quantities or status codes.

In Lua, array indexing starts at **1**, not 0 as in many programming languages.

Example:

```redis
EVAL "return {KEYS[1], KEYS[2], ARGV[1]}" 2 demo:lua:{sku42}:available demo:lua:{sku42}:reserved 5
```

Returns the two key names and argument `5`. **Even if the script only echoes key names**, multi-key Cluster calls must obey slot rules.

### 4.2. Pass Every Key Name in KEYS

Unsafe pattern:

```lua
-- Wrong: key name taken from ARGV.
local dynamicKey = ARGV[1]
return redis.call('GET', dynamicKey)
```

Correct pattern:

```lua
-- Correct: key name declared via KEYS[1].
return redis.call('GET', KEYS[1])
```

Redis requires accessed keys to be explicitly declared in the call's key list. Never assemble key names from data or generate them in a loop inside a script for arbitrary access. This rule is essential for **routing, slot verification, and key-access auditing** in Cluster.

`ARGV` is solely for **non-key** parameters such as `qty=2`, `expirySeconds=86400`, or `status=reserved`.

### 4.3. EVALSHA and the Script Cache

`SCRIPT LOAD` loads Lua code into the script cache and returns its **SHA1**:

```redis
SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Using the returned SHA1, clients invoke:

```text
EVALSHA <sha1-returned-by-script-load> 1 demo:lua:{sku42}:available
```

This avoids retransmitting the full source repeatedly. However, the script cache **must never be treated as permanent deployment storage**:

- Cache can vanish on restart, failover, `SCRIPT FLUSH`, or node changes.
- In Cluster, a script may not yet be loaded on the node owning a given slot.
- Redis 7.4+ can evict some scripts loaded via `EVAL`/`EVAL_RO` under applicable policies.
- `EVALSHA` can return `NOSCRIPT`; clients must support fallback reload/resend.

Never store only SHA1s in Java assuming every primary always holds the script.

### 4.4. EVAL_RO for Read-Only Scripts

Redis 7.0+ provides `EVAL_RO`/`EVALSHA_RO` for scripts **that perform no writes**:

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

A writing script does not become valid just by adding `_RO`; the server enforces read-only semantics. Read-only calls must still satisfy Cluster key/slot rules.

## 5. Safe Script Design Principles

Before coding business logic, apply a minimal contract:

1. **Explicit inputs:** fixed or bounded counts of `KEYS`/`ARGV`; never guess key names on Redis.
2. **Same slot:** keys read/written together share a hash tag.
3. **Read and validate before writing:** verify integer formats, bounds, key types, and business rules.
4. **Do not rely on rollback:** choose commands after the first write carefully to avoid runtime failures.
5. **Per-request idempotency:** duplicate requests must not re-apply increments/decrements.
6. **Time/volume limits:** no scanning millions of keys; no loops over unbounded inputs.
7. **Clear output contract:** distinguish applied, already processed, insufficient, and data errors.
8. **Testability:** model invariants and make test setups reproducible.
9. **Least privilege:** Redis users hold only required command and key permissions.
10. **Observability:** track errors, latency, retries, and app-side state.

### 5.1. Lua Runs on Redis, Not as a Free-Form App Runtime

Never write scripts depending on external HTTP, JDBC, the filesystem, or Java environment variables. Redis scripting is focused on very small, fast, predictable Redis data operations.

### 5.2. Distinguishing redis.call and redis.pcall

Inside a script:

```lua
local value = redis.call('GET', KEYS[1])
```

`redis.call` raises a Lua error if the Redis command fails, whereas:

```lua
local reply = redis.pcall('GET', KEYS[1])
```

`redis.pcall` returns an error table for the script to inspect. **Never use `pcall` to swallow errors and continue writing inconsistent state.** In safe designs, prefer pre-write checks and clear error replies.

## 6. Sample Problem: Reserving Stock by requestId

Design three keys sharing tag `sku42`:

| Key | Redis type | Contents |
| --- | --- | --- |
| `demo:lua:{sku42}:available` | Non-negative integer String | Available stock |
| `demo:lua:{sku42}:reserved` | Non-negative integer String | Reserved stock |
| `demo:lua:{sku42}:idem:req-001` | String with TTL | Idempotency marker for one request |

A successful reservation must satisfy:

\[
available_{\text{after}}=available_{\text{before}}-q
\]

\[
reserved_{\text{after}}=reserved_{\text{before}}+q
\]

with `q > 0` and `available_before >= q`.

Crucially, **`available + reserved` stays constant** across successful requests when no external actor edits either key; rejected insufficient-stock requests **change neither counter**.

A request ID already applied successfully must never re-update either counter when retried.

### 6.1. Initializing the Test Environment

```redis
DEL demo:lua:{sku42}:available demo:lua:{sku42}:reserved demo:lua:{sku42}:idem:req-001
SET demo:lua:{sku42}:available 5
SET demo:lua:{sku42}:reserved 0

CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
```

All three `CLUSTER KEYSLOT` calls must return the same slot number. Never run this `DEL` on production keys; this namespace is strictly for lab exercises.

## 7. Complete Lua Script: Validate First, Write Second

The script takes:

- `KEYS[1]`: available stock.
- `KEYS[2]`: reserved stock.
- `KEYS[3]`: marker for **the specific `requestId`**.
- `ARGV[1]`: positive integer quantity to reserve.

To avoid Lua 5.1 `tonumber` precision loss on huge integers, this example **explicitly caps values at 1,000,000,000**. That is an illustrative business cap, not Redis's maximum command limit.

```lua
-- reserve-stock.lua
-- KEYS[1] available, KEYS[2] reserved, KEYS[3] idempotency marker
-- ARGV[1] quantity: positive decimal integer, at most 1_000_000
-- Return 1 = applied; 2 = identical request already applied;
--        0 = insufficient inventory; Redis error = invalid state/input.

if #KEYS ~= 3 or #ARGV ~= 1 then
    return redis.error_reply('expected 3 keys and 1 argument')
end

local rawQty = ARGV[1]
if not rawQty:match('^[0-9]+$') then
    return redis.error_reply('quantity must be a decimal integer')
end

local qty = tonumber(rawQty)
if not qty or qty < 1 or qty > 1000000 then
    return redis.error_reply('quantity out of allowed range')
end

-- Read all involved keys BEFORE any writes.
local already = redis.call('GET', KEYS[3])
local availableRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2])

-- A reused request marker may only represent the same quantity.
if already then
    if already == rawQty then
        return 2
    end
    return redis.error_reply('request ID reused with different quantity')
end

if not availableRaw or not availableRaw:match('^[0-9]+$') then
    return redis.error_reply('available stock missing or malformed')
end

if reservedRaw and not reservedRaw:match('^[0-9]+$') then
    return redis.error_reply('reserved stock malformed')
end

local available = tonumber(availableRaw)
local reserved = tonumber(reservedRaw or '0')
local maxValue = 1000000000

if not available or not reserved or available > maxValue
        or reserved > maxValue then
    return redis.error_reply('stock value out of supported range')
end

if available < qty then
    return 0
end

if reserved > maxValue - qty then
    return redis.error_reply('reserved stock would overflow policy limit')
end

-- Only after validation are writes allowed.
redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
redis.call('SET', KEYS[3], rawQty, 'EX', 86400)

return 1
```

### 7.1. Reading the Result in Java

| Return | Meaning | Service action |
| --- | --- | --- |
| `1` | Request applied | Return success; record appropriate business state |
| `2` | `requestId` already processed with same quantity | Return idempotent success without re-updating stock |
| `0` | Insufficient stock | Reject reservation; do not spam retries |
| Redis error | Invalid input, data type, or abnormal state | Classify error, alert, investigate; never treat as success |

### 7.2. Why Read Everything Before Writing?

Suppose a script does:

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('INCRBY', KEYS[2], 1)
```

If `KEYS[2]` holds `"not-a-number"`, the second command errors **after the first already deducted stock**. Redis **does not automatically roll back** the first command when a script hits a runtime error.

In the full sample script, `GET` across all three keys and format validation occur **before the first write**. That dramatically reduces partial writes from wrong data types, though it cannot prevent rare environmental failures like out-of-memory errors.

### 7.3. Why Use DECRBY and INCRBY Instead of SET with New Numbers?

These two integer commands have crisp semantics and normally **preserve existing TTLs** on keys, unlike `SET` which can drop TTLs unless configured otherwise. Inputs are already bounded to prevent policy overflow.

The marker intentionally uses `SET ... EX 86400` for a 24-hour TTL. Choose a TTL **longer than the retry window** so markers do not expire before a retry arrives. If a marker expires before a retry, the script can **apply the request again**.

### 7.4. Limitations of a Simple Idempotency Marker

This sample stores only `quantity` under the marker without fingerprinting the full request: `userId`, `orderId`, `SKU`, operation type, and `schemaVersion` must be bound into **the marker key structure** and service contract. If a request ID is mistakenly reused for another operation, comparing quantity alone is insufficient.

In production, store a normalized request fingerprint, status, and retry-compatible retention, while evaluating durability of your authoritative data store.

## 8. Calling EVAL with Same-Hash-Slot KEYS

The full script can be bundled in a Java resource and sent via `EVAL`. For quick CLI practice, test a condensed version in Redis CLI:

```redis
EVAL "local q=tonumber(ARGV[1]); local a=tonumber(redis.call('GET',KEYS[1])); local r=tonumber(redis.call('GET',KEYS[2])); if not q or q<1 or q%1~=0 then return redis.error_reply('bad quantity') end; if not a or not r then return redis.error_reply('bad state') end; if a<q then return 0 end; redis.call('DECRBY',KEYS[1],q); redis.call('INCRBY',KEYS[2],q); return 1" 2 demo:lua:{sku42}:available demo:lua:{sku42}:reserved 2
```

On lab data `available=5`, `reserved=0`, expected output:

```text
EVAL -> 1
GET demo:lua:{sku42}:available -> "3"
GET demo:lua:{sku42}:reserved  -> "2"
```

**Note:** the condensed command only illustrates atomicity; it **lacks idempotency** and full pre-write type validation from Section 7's complete script. Never use the condensed version in production ordering paths.

### 8.1. Testing Repeated Requests

With the **full** script, using a fixed marker for the same request:

```text
Attempt 1:
  EVAL <script> 3 availableKey reservedKey idemKey 2
  -> 1

Attempt 2, same idemKey and quantity 2:
  EVAL <script> 3 availableKey reservedKey idemKey 2
  -> 2

Attempt 3, same idemKey but quantity 3:
  -> Redis error: request ID reused
```

`<script>`, `availableKey`, etc. are **placeholders**, not literal CLI lines. Run this via Java or pass the full source to `EVAL`.

## 9. Redis Cluster Limits for Lua

### 9.1. Do Not Run Scripts Across Two Slots

Key examples:

```text
demo:lua:{sku42}:available  -> sku42's slot
demo:lua:{sku43}:available  -> sku43's slot
```

Attempting a script referencing two keys in different slots:

```redis
EVAL "return redis.call('MGET', KEYS[1], KEYS[2])" 2 demo:lua:{sku42}:available demo:lua:{sku43}:available
```

cannot execute as a valid multi-slot operation in standard Redis Cluster. When tags differ, servers/clients typically return `CROSSSLOT`.

**Never try to catch this error and send the same script to another node.** Key distribution depends on hash slots, not which node you connected to.

### 9.2. Lua Is Not a Cross-Slot Transaction Mechanism

Common design mistakes:

- Passing keys from different slots inside `ARGV` and calling `redis.call`.
- Using `KEYS` to scan keys inside the script and reading discovered names.
- Calling `EVAL` sequentially on multiple nodes and treating the combined calls as one transaction.
- Using `FCALL` instead of `EVAL` assuming Functions bypass slot constraints.
- Giving **every** account system-wide the same hash tag so one script handles all of them, creating a hot slot.

When data must span slots, use orchestration, Sagas, outboxes, or a transactional database when strong cross-entity atomicity is required.

### 9.3. Never Use KEYS/SCAN Inside a Script to Discover Keys

A script scanning the keyspace for keys to update causes several problems:

1. Impossible to guarantee keys were pre-declared and share a slot.
2. Execution time can grow unpredictably.
3. Redis is blocked from serving other clients while the script runs.
4. Hard to test correctness as topology and keysets evolve.

Have **the Java application precompute the key list**, validate its structure, and pass it in `KEYS[]`. If the list is huge, split the task or redesign the data model.

## 10. Redis Functions: Named Libraries and Cleaner Lifecycles

Redis Functions (Redis 7.0+) deploy Lua logic as **Redis-managed function libraries**, rather than sending script source or relying solely on the script cache.

A Lua library can declare:

```lua
#!lua name=inventorylib
redis.register_function('get_available', function(keys, args)
    local value = redis.call('GET', keys[1])
    return value or false
end)
```

Save this in a UTF-8 file such as `inventorylib.lua` and load it into Redis using `FUNCTION LOAD`. Example loading with `redis-cli` via stdin in a lab:

```bash
redis-cli -h 127.0.0.1 -p 7000 -x FUNCTION LOAD < inventorylib.lua
```

`inventorylib.lua` is an **illustrative filename in the learner's deployment workflow**; this lesson does not require adding files to the repository. In Redis Cluster, deploy the library to **all primaries that may serve it**; never assume loading on one primary propagates automatically to every other primary.

Invoke the function with:

```redis
FCALL get_available 1 demo:lua:{sku42}:available
```

General syntax:

```text
FCALL functionName numkeys [key ...] [arg ...]
```

Just like `EVAL`, keys must be declared explicitly and respect slots. `FCALL` does not enable cross-slot transactions.

### 10.1. Read-Only Functions with FCALL_RO

If a function only reads, register it with the `no-writes` flag:

```lua
#!lua name=inventory_readlib

redis.register_function{
    function_name = 'available_ro',
    callback = function(keys, args)
        return redis.call('GET', keys[1]) or false
    end,
    flags = {'no-writes'}
}
```

Once the library is loaded, call:

```redis
FCALL_RO available_ro 1 demo:lua:{sku42}:available
```

`FCALL_RO` is a read-only API; the server requires the function to be marked and enforces read-only constraints. **Never mark a writing function `no-writes`** to bypass ACLs or replica restrictions.

### 10.2. How Are Scripts and Functions Similar or Different?

| Criterion | Lua via EVAL/EVALSHA | Redis Functions |
| --- | --- | --- |
| Invocation | `EVAL` or `EVALSHA` | `FCALL` or `FCALL_RO` |
| Identifier | Script source or SHA1 | Function name in library |
| Deployment | Client sends source/caches it | Deploy library via `FUNCTION LOAD` |
| Lifecycle | Script cache can be lost/evicted | Functions managed and persisted alongside Redis data per config |
| Keys on Cluster | Involved keys declared, same slot | Same key and slot rules |
| Execution atomicity | Yes, no other commands interleave | Yes, per function execution semantics |
| Runtime error rollback | No automatic rollback | No automatic rollback |
| Administration | Cache/source and `NOSCRIPT` | Library catalog, version/deploy, `FUNCTION LIST`/`FUNCTION DELETE` |

For simple, rarely changing tasks, `EVAL`/`EVALSHA` suffices. For shared reusable logic needing independent deployment management, Functions offer clear library naming and lifecycle benefits.

### 10.3. Versioning Function Libraries

Never casually run `FUNCTION LOAD REPLACE` on a library shared by multiple services without verifying compatibility. Instead:

- Document `KEYS`, `ARGV`, return values, and errors.
- Include versions in library/function names or maintain backward compatibility.
- Test on a staging Cluster matching production.
- Roll out across primaries methodically and verify with `FUNCTION LIST`.
- Switch clients to the new function only after target nodes hold the library.
- Keep a rollback plan or side-by-side deployment when APIs change.

Functions participate in Redis persistence/replication, yet rolling them out across independent primaries remains an operational responsibility requiring careful control.

## 11. Long Scripts: CPU, Blocking, and Time Limits

While a Lua script runs, Redis prevents other clients' commands from interleaving. This is an atomicity strength **and an operational risk**.

A script with a giant loop:

```lua
-- Do not run in production: anti-pattern example.
local total = 0
for i = 1, 100000000 do
    total = total + i
end
return total
```

can stall Redis from answering normal traffic for a noticeable duration. Redis provides `lua-time-limit` to detect slow scripts; once exceeded, the server accepts emergency control commands, **yet never treats the timeout as a safe rollback**.

### 11.1. SCRIPT KILL and Safety Boundaries

`SCRIPT KILL` can terminate a running script **if it has not performed any writes**. Once a script mutates data, standard termination is restricted to prevent aborting mid-write.

Do not rely on "if it times out, Redis will definitely kill the script and restore data." That is false for both availability and data integrity.

### 11.2. Bounding Redis Operations Inside a Script

A well-behaved script should have:

- A fixed or tightly bounded key count.
- A predictable count of `redis.call` invocations.
- No loops driven by an unbounded input array.
- Never hundreds of thousands of IDs in a single `EVAL`.
- Never a gigantic returned array saturating client memory.
- P95/p99 latency tracking and runtime error counts by script/function name.

If millions of events must be processed, batch at the ingestion layer using suitable Redis structures rather than cramming everything into one long Lua script.

## 12. Lua Errors, redis.pcall, and Partial-Write Risk

### 12.1. Errors Before Writing

```lua
local raw = redis.call('GET', KEYS[1])
if not raw or not tonumber(raw) then
    return redis.error_reply('invalid stock')
end
redis.call('DECRBY', KEYS[1], 1)
return 1
```

When data is missing or non-numeric, the script errors before mutating Redis. This state is straightforward to handle.

### 12.2. Errors After Writing

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('INCRBY', KEYS[2], 1)
```

If `KEYS[2]` holds non-integer data, the second command errors while `KEYS[1]` **has already been decremented**. "Atomic execution" does not mean "all-or-nothing rollback."

### 12.3. Encoding Business Outcomes Clearly

Distinguish:

- `0`: valid business condition not met (e.g., insufficient stock).
- `1`: newly updated successfully.
- `2`: duplicate request already applied earlier.
- Redis error: bad schema, bad arguments, wrong type, or infrastructure error.

Never catch every Redis exception and turn it into `0`. Doing so disguises infrastructure outages as legitimate business rejections.

### 12.4. Load-Time Syntax Errors vs. Runtime Errors

A script failing to load due to syntax errors **differs** from a loaded script hitting `WRONGTYPE`, overflow, or broken invariants at runtime. Test suites must cover both rather than testing only the "happy path."

## 13. Idempotency and Retrying Under Timeouts

Suppose a Java service sends a reservation call:

```text
Java -> EVAL -> Redis applies qty=2
Redis -> returns 1, but reply is lost on the network
Java -> times out, unsure whether execution occurred
Java -> retries EVAL
```

Without an idempotency marker, stock can be deducted **a second time**.

With Section 7's complete script, retrying with **the same marker** returns `2` and leaves counts untouched.

### 13.1. Choosing a Unique requestId

Generate the request ID at the business boundary and keep it identical across retries of **that same logical request**. Never generate a fresh UUID on each retry of an existing request, or duplicate detection is defeated.

### 13.2. Markers Must Share the Hash Slot

```text
demo:lua:{sku42}:available
demo:lua:{sku42}:reserved
demo:lua:{sku42}:idem:req-001
```

If the marker were named `idem:req-001` (missing the shared hash tag), the three-key script would fail with `CROSSSLOT`. A minor key-builder bug can break the entire atomic design.

### 13.3. Marker TTL Must Cover the Retry Window

If a marker expires after 5 minutes while requests may retry up to 2 hours later, retried requests look brand new and re-apply. Size TTLs to match retry windows, SLAs, and event retention; for long-term deduplication, use a more durable store.

### 13.4. When Is Retrying Safe?

| Situation | Response |
| --- | --- |
| `CROSSSLOT` | Fix data model/key builder; retrying as-is will never succeed |
| `MOVED` | Cluster-aware client refreshes slot map/routing |
| `ASK` | Temporary redirect via client's `ASKING` handling |
| `TRYAGAIN` | Bounded retry with backoff; investigate resharding |
| `NOSCRIPT` | Reload or resend script via client mechanism |
| Timeout after write command | **Execution uncertain**; retry only if idempotent or reconciled |
| `WRONGTYPE` | Investigate data/schema mismatch; do not retry forever |
| Business reply `0` | Condition not met; normally not a network error |

## 14. MOVED, ASK, and TRYAGAIN in Cluster

Redis Cluster issues redirects when a client sends commands to a node not owning the slot:

- **`MOVED`:** slot permanently lives on another node; update routing table.
- **`ASK`:** slot is migrating; redirect temporarily preceded by `ASKING`.
- **`TRYAGAIN`:** transient state during resharding when an operation cannot finish immediately.
- **`CROSSSLOT`:** declared keys span different slots; design bug, not a redirect.

Suppose two same-tag keys sit mid-resharding: key A has migrated to the target node while key B remains on the source node. A script touching both keys **can temporarily fail** even though they share a slot. Thus "same slot" is a data-model prerequisite, not a guarantee of 100% uptime at every instant.

### 14.1. Clients Cannot Rescue Every Error

Cluster-aware clients handle routing redirects automatically, but cannot fix:

- Scripts accessing undeclared keys.
- Scripts referencing keys in different slots.
- Non-idempotent retry logic.
- Overly slow scripts.
- Partial writes before runtime errors.
- Function libraries missing from a target node.

Never wrap all errors in an infinite retry loop.

## 15. Redis Functions and Access Control

Scripts and Functions execute server-side logic that can mutate data. Read-only APIs should use:

- `EVAL_RO`/`EVALSHA_RO` where appropriate and supported.
- `FCALL_RO` with functions registered `no-writes`.

Restrict access via **Redis ACLs**, namespaces, and dedicated service accounts. Never grant `FUNCTION LOAD`/`FUNCTION DELETE` to runtime apps that only need to call pre-deployed functions.

Remember that Redis Functions run with the caller's permitted commands and keys. Never treat functions as a way to bypass business authorization checks.

### 15.1. Watch Out for Sensitive Data in Logs

Scripts receive `KEYS` and `ARGV`, which may carry account names, request IDs, or parameters. Never dump full arguments into logs/traces if they contain tokens, PII, or sensitive payloads.

Error replies returned by scripts should be concise and informative **without leaking** contents or keys outside the caller's scope.

## 16. Concurrency Testing: Must Use Real Parallel Clients

One single-threaded script call succeeding never proves race freedom. Spawn multiple concurrent connections/tasks against **the same keys** and verify invariants once all finish.

### 16.1. Designing an Inventory Test Suite

Initialize:

```text
available = 100
reserved  = 0

200 independent requests
each requesting qty = 1
each carrying its own requestId/marker
```

In a healthy environment with no network/infra failures where each request runs once:

- Requests returning `1` must not exceed **100**.
- Remaining requests return `0` for insufficient stock.
- `available >= 0` at every observed moment after calls.
- `available + reserved = 100`.
- `reserved = count of accepted requests`.
- Resending a previously succeeded request with **the same marker** returns `2` without changing totals.
- Reusing a succeeded marker with a different quantity must be rejected.

These are **testable invariants**, not just glancing at logs for "zero exceptions."

### 16.2. Test Matrix

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Valid request | qty=2, available sufficient | Returns 1, both counts shift properly |
| Insufficient stock | qty > available | Returns 0, counts unchanged |
| Duplicate request | Same marker and qty | Returns 2, no additional writes |
| Reused ID with different data | Same marker, different qty | Redis error |
| Concurrent last unit | 20 clients race for 1 unit | Exactly one succeeds |
| 200 requests / 100 units | 200 distinct markers | No overselling, total preserved |
| Wrong-type `reserved` | `SET reserved invalid` beforehand | Errors before writing; `available` untouched |
| Missing `available` | Delete `available` key | Errors before writing |
| Key in different slot | Change marker's tag | `CROSSSLOT` or equivalent error |
| Timeout then retry | Deliberately drop reply in test client/proxy | Same marker prevents double deduction |
| Active resharding | Migrate slot in Cluster lab | Client handles redirects/retries cleanly without corrupting state |
| Function missing on target node | Run `FCALL` on node lacking library | Clear missing-function/deploy error handling |

### 16.3. Testing the Last Unit with Two Terminals

On a Redis Cluster lab:

```redis
SET demo:lua:{sku99}:available 1
SET demo:lua:{sku99}:reserved 0
```

In two terminals, stage two `EVAL` calls on the same stock keys with **different markers** and trigger them simultaneously.

When the script checks and updates **inside one execution**, only one request succeeds; the other sees the decremented stock and returns `0`.

Use the full script or Java adapter—never leave a client-side `GET` then `DECRBY` across terminals as the final solution, as that is the exact race condition being eliminated.

### 16.4. Do Not Blame Every Failure on Race Conditions

If a test unexpectedly fails, triage carefully:

- Lab data was not reset; a previous run's marker TTL is still live.
- Keys do not share a hash slot.
- Lua returned a validation/`WRONGTYPE` error.
- Connection/timeout errors left request execution uncertain.
- `NOSCRIPT` or an undeployed Function library.
- Resharding/redirects.
- An actual bug in inventory-balance logic.

Fix code only after pinpointing the root cause; never blindly raise retry counts just to make tests pass.

## 17. Java Harness: Driving Contention with ExecutorService

To reproduce concurrency reliably, use Java's `ExecutorService` with an adapter calling Redis Cluster. The adapter decouples Jedis/Lettuce APIs from invariant assertions.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentReservationTest {
    public interface ReservationGateway {
        // 0 insufficient, 1 applied, 2 duplicate
        long reserve(String requestId, long quantity) throws Exception;
        long available() throws Exception;
        long reserved() throws Exception;
    }

    public static void run(ReservationGateway gateway) throws Exception {
        int numberOfRequests = 200;

        ExecutorService pool = Executors.newFixedThreadPool(24);
        try {
            List<Callable<Long>> jobs = new ArrayList<>();
            for (int i = 0; i < numberOfRequests; i++) {
                final int id = i;
                jobs.add(() -> gateway.reserve("req-" + id, 1));
            }

            // invokeAll starts work on several worker threads.
            List<Future<Long>> results = pool.invokeAll(jobs);

            int applied = 0;
            int insufficient = 0;
            for (Future<Long> future : results) {
                long result = future.get();
                if (result == 1) {
                    applied++;
                } else if (result == 0) {
                    insufficient++;
                } else {
                    throw new AssertionError("Unexpected result " + result);
                }
            }

            if (applied != 100 || insufficient != 100) {
                throw new AssertionError(
                    "expected 100 applied + 100 insufficient");
            }

            long available = gateway.available();
            long reserved = gateway.reserved();

            if (available != 0 || reserved != 100) {
                throw new AssertionError(
                    "inventory invariant broken: " + available
                    + " / " + reserved);
            }

            long repeated = gateway.reserve("req-0", 1);
            // req-0 might have failed if it lost the race.
            // This assertion is only valid if req-0 was accepted;
            // a real test must record each request's original result.
            System.out.println("Retry req-0 result = " + repeated);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Conditions for this test to be valid:** every run must start with **fresh or cleanly reset keys**, including all markers, initialized to `available=100`, `reserved=0`. Run no other tasks against the lab keys concurrently.

This code extracts the gateway interface so you can test Jedis Cluster, Lettuce Cluster, or another driver. The total assertions assume all 200 requests completed normally without infra errors or cancellations. If timeouts happen, classify outcomes as **unknown** and reconcile rather than treating them as `0`.

### 17.1. Testing Retries More Accurately

To prove duplicate requests do not double-write:

1. Record a `requestId` that returned **`1`**.
2. Call again with **the exact same `requestId` and quantity**.
3. Confirm it returns `2`.
4. Compare `available` and `reserved` before and after the retry; they must be **unchanged**.
5. Send the same `requestId` with a different quantity; expect an error.
6. Repeat across multiple accepted requests, not just one hardcoded ID.

In automated tests, maintain a `Map<requestId, originalResult>` so you do not accidentally pick a request that originally returned `0` as your duplicate-replay test case.

## 18. Integrating Jedis Cluster with EVAL: Core Rules

A Java app using Jedis needs a **cluster-aware client** and must pass keys according to contract. Conceptual example:

```java
// Pseudocode API call; adapt to Jedis version in the project.
String available = "demo:lua:{sku42}:available";
String reserved = "demo:lua:{sku42}:reserved";
String marker = "demo:lua:{sku42}:idem:req-001";

// 'luaSource' is the full content of the validated reserve-stock.lua.
Object reply = cluster.eval(
    luaSource,
    3,
    available,
    reserved,
    marker,
    "2"
);
```

Exact `eval` signatures on `JedisCluster`/`RedisClusterClient` vary across Jedis versions. The snippet illustrates **Redis's contract**: source, `numkeys=3`, three keys, then one `ARGV`; use the official overload for your actual dependency.

Before calling:

- Use a unified key builder so all three keys **share the same tag**.
- Never pass key names in `ARGV`.
- Never send commands over a single standalone connection to an arbitrary node expecting Cluster redirects to fix everything.
- Configure timeouts, bounded retries, and latency tracking.
- Auto-retry write scripts only with **proper idempotency markers**.
- Decode integer replies and Redis errors explicitly in your adapter; never coerce everything to booleans.

### 18.1. Key Builder for One SKU

```java
public final class InventoryKeys {
    private InventoryKeys() {}

    private static String tag(String skuId) {
        if (skuId == null || !skuId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return "{sku:" + skuId + "}";
    }

    public static String available(String skuId) {
        return "prod:shop:inventory:" + tag(skuId) + ":available";
    }

    public static String reserved(String skuId) {
        return "prod:shop:inventory:" + tag(skuId) + ":reserved";
    }

    public static String marker(String skuId, String requestId) {
        if (requestId == null
                || !requestId.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IllegalArgumentException("Invalid request ID");
        }
        return "prod:shop:inventory:" + tag(skuId)
            + ":idem:" + requestId;
    }
}
```

Keys for the same SKU hash via tag `sku:ID`, keeping markers across different request IDs in the same slot. Never allow user input containing arbitrary `{`/`}` characters to corrupt hash tags.

## 19. Testing Cluster Under Active Resharding

Testing only on a **static, idle** Cluster is not enough to prove an adapter handles topology changes.

### 19.1. Setup

- Test Redis Cluster with at least several primaries.
- Isolated lab key prefixes; never migrate production slots for a lesson test.
- Identify key slots via `CLUSTER KEYSLOT`.
- Cluster-aware client, redirect/latency logging, and cluster observability.
- Data snapshot or clean reset script if the test is interrupted.

### 19.2. Scenario

While Java threads send scripts against **the same tag**, trigger slot resharding following your Cluster lab's admin procedure. Observe:

1. Calls receiving clean success replies.
2. Calls encountering `ASK`/`MOVED`/`TRYAGAIN`.
3. Timeouts leaving outcomes uncertain.
4. Client slot-map refreshes and bounded retries.
5. Idempotency markers once topology stabilizes.
6. Final `available + reserved` sum and count of actually accepted requests.

You do not need **zero exceptions** mid-reshard; what matters is **preserving invariants**, classifying errors deterministically, and recovering cleanly.

### 19.3. Function Deployment Must Track Topology

When using `FCALL` and a library is missing on a new primary, apps see undefined-function errors. Functions governance must cover every primary in the Cluster as well as node additions and topology shifts.

## 20. Observability and Incident Troubleshooting

| Signal | Likely cause | What to check |
| --- | --- | --- |
| `CROSSSLOT` | Mismatched tag in key builder; undeclared dynamic keys | Print sanitized key list, run `CLUSTER KEYSLOT` |
| `NOSCRIPT` | Script cache lacks SHA1 | Reload script/source via client mechanism |
| Function not found | Library undeployed on serving node | Check `FUNCTION LIST` and rollout pipeline |
| `MOVED` | Stale client slot map after topology change | Cluster-aware routing/refresh |
| `ASK` / `TRYAGAIN` | Slot migrating or transient condition | Bounded retry; check resharding |
| `WRONGTYPE` | Key written with wrong type | Trace writer; never overwrite unknown data blindly |
| Script timeout/`BUSY` | Logic running too long | Bound loops, inspect `lua-time-limit`, profile |
| Negative stock | Broken validation or non-atomic external writer | Audit all writers and invariants |
| Unexpected total stock change | Duplicate retry or mid-write script error | Idempotency, reconciliation, and outcome logs |
| Rising latency | Hot slot, slow script, high single-key contention | Shard data / reduce script CPU |

### 20.1. Measuring Execution Duration

Redis offers general inspection tools like `SLOWLOG GET`, `INFO commandstats`, and client metrics. Combine them with:

- Java timers labeled by **script/function name**, never thousands of arbitrary SHAs.
- Outcome counters for `applied`, `duplicate`, `insufficient`, `error`, and `unknown`.
- Retry rates and retry durations.
- Routing errors by node/slot.
- Max retry exhaustions and timeouts.
- Periodic invariant checks against authoritative data.

Never record full `ARGV` payloads holding personal data in telemetry.

### 20.2. Do Not Overlook Other Writers

A script only enforces the logic **of that script in one invocation**. If another service arbitrarily calls `SET available -100`, invariants break despite a flawless script. Use Redis ACLs and architecture boundaries so every mutation goes through the same business contract.

## 21. Common Misconceptions

| Misconception | Consequence | Sound principle |
| --- | --- | --- |
| Lua script = ACID rollback | Partial writes after runtime errors | Atomic execution does not auto-rollback |
| `EVAL` can read/write any Cluster key freely | `CROSSSLOT` / invalid access errors | Declare keys and share a slot |
| Same node suffices for multi-key scripts | Multi-key calls still fail | Requirement is **same hash slot** |
| Pass key names inside `ARGV` | Breaks Cluster/key-routing contract | Key names belong in `KEYS` |
| Functions cross slots even though Lua cannot | Same errors occur | `FCALL` obeys the exact same key/slot rules |
| Long scripts auto-rollback on timeout | Blocks server; no rollback | Bound operations and runtime |
| `redis.pcall` makes errors vanish | Masks bugs and corrupts state | Catch and handle errors intentionally |
| Single-client tests prove race safety | Misses real contention bugs | Use parallel clients and invariant checks |
| Timeout = failed without writing | Retries double-deduct stock | Outcome unknown; enforce idempotency |
| `NOSCRIPT` means data loss | Confuses script cache with dataset | Reload scripts per policy |
| Tenant-wide hash tags are always better | Hot slots | Tag along the smallest atomic boundary |
| `EVALSHA` always exists on every node | Breaks on failover or new nodes | Handle cache misses |
| `FCALL` only needs deploying on one primary | Other primaries lack library | Roll out and verify per primary |
| Counting `applied` responses is enough testing | Misses `reserved`/`available` drift | Assert invariants, retries, and duplicates |
| Pipelining is a transaction alternative | Commands can still interleave | Pipelining does not provide atomicity |
| Scripts can send emails atomically | External side effects never roll back | Use outbox/Saga when needed |
| Same-tag keys never error | Resharding can still emit `TRYAGAIN` | Bounded retries and migration monitoring |

## 22. Redis CLI Practice Exercises

Exercises use a **Redis Cluster lab** and the `demo:lua:` prefix. Never delete data or reshard slots in production environments serving real users.

### Exercise 1. Confirming Hash Slots

```redis
CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
CLUSTER KEYSLOT demo:lua:{sku43}:available
```

**Expected:** the first three keys share a slot; the `sku43` key is not guaranteed to match.

### Exercise 2. Running Lua to Read One Key

```redis
SET demo:lua:{sku42}:available 5
EVAL "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

**Expected:** returns `"5"`. Explain the role of `1` after the script source.

### Exercise 3. Testing EVALSHA

```redis
SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Save the returned SHA1, then run:

```text
EVALSHA <actual-sha1> 1 demo:lua:{sku42}:available
```

**Expected:** matches the loaded script on the node holding that cache entry. Try on a node without it (in a controlled lab) to observe `NOSCRIPT`.

### Exercise 4. Competing for One Unit

```redis
SET demo:lua:{sku99}:available 1
SET demo:lua:{sku99}:reserved 0
```

Use **two clients** to send the reservation script concurrently with distinct markers. **Expected:** one returns success and the other returns insufficient stock; `available=0`, `reserved=1`, never negative.

### Exercise 5. Testing Idempotency

Run the complete script twice with marker `demo:lua:{sku42}:idem:req-001` and quantity 2. Verify:

- First call succeeds and returns `1`.
- Second call returns `2` with no further updates.
- Third call reusing the marker with a different quantity is rejected.

Never create a new marker when retrying the same request.

### Exercise 6. Wrong Type Before Writing

```redis
SET demo:lua:{sku42}:available 5
SET demo:lua:{sku42}:reserved "invalid"
```

Run the complete script with a new marker. **Expected:** errors before writing; `available` remains `5`. Restore clean lab data before the next exercise.

### Exercise 7. Keys in Different Slots

```redis
EVAL "return redis.call('MGET', KEYS[1], KEYS[2])" 2 demo:lua:{sku42}:available demo:lua:{sku43}:available
```

**Expected:** fails as an invalid cross-slot operation in standard Redis Cluster. Contrast this design error with `MOVED`.

### Exercise 8. Read-Only Function

Create library `inventory_readlib` per Section 10, load it onto the required Cluster lab primaries, then run:

```redis
FCALL_RO available_ro 1 demo:lua:{sku42}:available
```

**Expected:** current available stock value; the function cannot run write commands when configured with `no-writes`.

### Exercise 9. Reconciling Invariants Across Many Requests

Reset `available=100`, `reserved=0`, and clear old lab markers; run Section 17's Java harness with 200 unique request IDs.

**Expected when all requests execute cleanly:** exactly 100 `applied`, 100 `insufficient`, `available=0`, `reserved=100`. If network errors arise, classify unknown outcomes and reconcile before checking totals.

### Exercise 10. Critiquing a Broken Approach

A team proposes:

```text
GET available
if available >= 1:
    DECRBY available 1
    INCRBY reserved 1
```

Identify **at least three flaws**: a race window, no duplicate-retry protection, and no atomic guarantee spanning both writes as one decision. Then explain how a safe script fixes them and **which limits still remain**.

## 23. Design Scenario: Order State Update and Outbox

A payment service must mark `order42` as `PAID` and emit a work message for that order.

Key design:

```text
prod:shop:order:{order42}:state
prod:shop:order:{order42}:version
prod:shop:order:{order42}:outbox
prod:shop:order:{order42}:idem:<request-id>
```

All keys share tag `order42`. A script can:

1. Accept `requestId`, expected version, and target state.
2. Read the idempotency marker, state, and version, checking data types.
3. Reject invalid state transitions or version mismatches.
4. Write state/version and append an entry to the Redis Stream outbox in one execution after pre-write validation.
5. Write the idempotency marker and return the result code.

**However**, having an entry in a Redis Stream outbox does not mean an email was sent or a PostgreSQL row committed. If authoritative state lives in another database, use **transactional outbox in that database** or orchestration/Saga matching your consistency needs.

### 23.1. When Not to Use This Script

If the outbox sits in one slot and the order in another, or an order must transfer funds between two users' wallets in different slots, **do not** force all system keys into one hash tag just to run a script. Re-evaluate data boundaries and pick suitable guarantees.

### 23.2. Architectural Questions

- What happens if the script updates state successfully and then fails while appending to the outbox?
- Should the idempotency marker be written before or after the mutations, and what risks does each order carry?
- If Redis fails over after returning `1` but before durable persistence/replication finishes, what is the source of truth?
- If an outbox event is consumed twice, how must consumers enforce idempotency?
- When two script versions coexist during a rollout, how do you preserve schema compatibility?

## 24. Pre-Production Deployment Checklist

1. **Proper boundaries:** scripts access only declared keys sharing a slot on standard Redis Cluster.
2. **Consistent key builders:** hash-tag by SKU/order/queue; verify with `CLUSTER KEYSLOT`.
3. **Never hide keys in `ARGV`:** real key names go in `KEYS`.
4. **Validate before writing:** check integers, key types, overflow, and business preconditions.
5. **Never confuse atomicity with rollback:** guard against errors after the first write.
6. **Idempotency:** stable `requestId` across retries, same-slot marker, and sufficient TTL.
7. **Clear outputs:** separate `applied`/`duplicate`/`rejected`/`error`/`unknown`.
8. **Bounded scripts:** no keyspace scans, no unbounded input loops, no heavy CPU work.
9. **Access control:** runtime users get minimal command/key/function permissions; separate admin deploy credentials.
10. **Cluster-aware clients:** handle `MOVED`, `ASK`, `TRYAGAIN`, `NOSCRIPT`, and missing functions.
11. **Bounded retries:** timeouts on writes mean uncertain execution; never retry blindly.
12. **Multi-client testing:** drive 20–200 concurrent tasks on the same keys, not single-threaded unit tests alone.
13. **Invariant testing:** zero overselling, conserved totals, no duplicate writes, errors never corrupt counts.
14. **Data-error tests:** wrong types, missing keys, negative/non-integer/out-of-range quantities.
15. **Topology tests:** test resharding and failover in a Cluster lab, verifying markers and reconciliation.
16. **Version verification:** align Jedis/Lettuce APIs and Redis Functions with deployed server versions.
17. **Observability:** track p95/p99 latency, errors, retries, unknown outcomes, and hot slots.
18. **Recovery readiness:** backups/persistence, schema versioning, source of truth, and reconciliation runbooks.
19. **Never mix external transactions:** use outbox/Saga or DB transactions where required.
20. **Never break sharding with broad hash tags:** partition along the smallest atomic boundary.

## 25. Official References

- Redis — [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/): `EVAL`, `EVALSHA`, `KEYS`, and `ARGV`.
- Redis — [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/): organizing libraries, `FUNCTION LOAD`, `FCALL`.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, hash tags, `MOVED`, `ASK`, and resharding.
- Redis — [EVAL](https://redis.io/docs/latest/commands/eval/), [EVALSHA](https://redis.io/docs/latest/commands/evalsha/), [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/): command syntax.
- Redis — [SCRIPT KILL](https://redis.io/docs/latest/commands/script-kill/): limits on stopping slow scripts.
- Redis — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): difference between execution atomicity and rollback.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): connecting and using Redis from Java.

**Conclusion:** Lua and Redis Functions pack small operations into **one atomic decision inside Redis**, yet they do not turn Redis Cluster into a distributed transactional database or auto-rollback failing scripts. To deploy safely, choose **same-hash-slot keys**, declare them in `KEYS`, validate all conditions before writing, enforce idempotency on retries, and test with **concurrent clients asserting explicit invariants**. Combined with runtime bounds, function/script cache management, monitoring, and recovery plans, Java applications can leverage scripting effectively without compromising data correctness.
