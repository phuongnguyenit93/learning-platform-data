# FUNCTION LOAD, FCALL, and Library Lifecycle

Redis provides more than commands for Strings, Hashes, Sets, Sorted Sets, and Streams. For business workflows that must check conditions and update data directly on the server, Redis also supports **Lua scripting** and, since **Redis 7.0**, **Redis Functions**. A Function is a piece of logic registered inside a **library** managed by Redis; Java applications invoke existing functions by name rather than resending the full source code every time.

Three central design questions are: **how are libraries loaded and updated**, **how do clients invoke functions and pass key names**, and **what happens on restart, failover, or deployment of a new library version**? This lesson focuses on `FUNCTION LOAD`, `FCALL`, and `FCALL_RO`, together with the library lifecycle: inspection, testing, replacement, backup, restoration, deletion, and operations.

Its scope falls within the **Lua and Functions** chapter of the Redis module. The lesson also connects to transactions, Redis Cluster key design, Java clients, and performance diagnostics: Functions reduce round trips and execute logic in isolation on the server, yet **they do not automatically create rollback, idempotency, or absolute durability** for a business workflow.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish **`EVAL`/`SCRIPT LOAD`/`EVALSHA`** from **`FUNCTION LOAD`/`FCALL`**.
- Write a valid Lua library with the `#!lua name=...` shebang and `redis.register_function`.
- Call `FCALL function numkeys key... arg...`; understand the two parameter tables `keys` and `args` inside callbacks.
- Declare read-only functions using the `no-writes` flag and invoke them with `FCALL_RO`.
- Use `FUNCTION LIST`, `FUNCTION STATS`, and know how to handle missing-function errors.
- Understand the meaning and risks of `FUNCTION LOAD REPLACE`, `FUNCTION DELETE`, and `FUNCTION FLUSH`.
- Use `FUNCTION DUMP`/`FUNCTION RESTORE` appropriately and distinguish them from key-level `DUMP`/`RESTORE`.
- Plan releases, rollbacks by **redeploying tested library code**, backups, startup checks, and Redis Cluster rollouts.
- Recognize limits around post-write function errors, timeouts, retries, multi-slot keys, and long-running code.

## 2. Why Does Redis Have Functions If It Already Has EVAL?

Before Redis 7.0, applications sent Lua via `EVAL` or loaded it into the **script cache** with `SCRIPT LOAD` and called `EVALSHA`. That approach works but carries management overhead: applications must track script bodies or SHA1 digests, recover when the script cache vanishes on restart, failover, or `SCRIPT FLUSH`, and prevent application versions from calling the wrong logic.

Redis Functions solve the problem of **server-side code lifecycle management**: libraries are objects managed by Redis and integrated into Redis persistence and replication, rather than ephemeral scripts in a cache.

| Criterion | `EVAL` / `EVALSHA` | Redis Functions |
| --- | --- | --- |
| Code release | Client sends script or loads script cache | Deployment managed via `FUNCTION LOAD` |
| Invocation identifier | Source code or SHA1 | Registered **function name** |
| Organization unit | Standalone script | **Library** containing one or more functions |
| Lifecycle across restarts | Script cache may vanish; clients must reload | Functions are persisted/replicated via Redis mechanisms |
| Updating logic | Swap code/SHA1 on clients and cache | `FUNCTION LOAD REPLACE` for the whole library |
| Management | `SCRIPT EXISTS`, `SCRIPT FLUSH`… | `FUNCTION LIST`, `FUNCTION STATS`, `FUNCTION DELETE`… |
| Execution isolation | Runs on server without other commands interleaving | Same |
| Auto-rollback on post-write error | **No** | **No** |

**Do not confuse "persisted function" with "fsynced transaction that can never be lost."** Redis still depends on RDB/AOF settings, replication, and failover. What Functions clearly improve is **managing and deploying server-side code**.

### 2.1. Responsibility Diagram

```mermaid
flowchart LR
    A["App repository / Lua source"] -->|"Deployment: FUNCTION LOAD"| B["Redis function library"]
    B --> C["Function quota_consume_v1"]
    B --> D["Function quota_read_v1"]
    E["Java API"] -->|"FCALL"| C
    E -->|"FCALL_RO"| D
    C -->|"GET / DECRBY"| F["Redis String quota"]
    D -->|"GET"| F
    B -.->|"Persistence / replication"| G["AOF / RDB / replica"]
```

Applications must manage library **source code** as a deployment artifact: versioned in Git, tested, reviewed, and tracked by who loaded which version. Redis stores the running library; Redis does not replace organizational approval or rollout strategies.

## 3. Concepts of Library, Function, and Name Scope

A **library** has a name, an engine, and source code containing at least one function registration. For standard Redis Functions, the currently supported engine is **`lua`**.

Logical structure example:

```text
Redis server
  └─ Library: quota_lib_v1
       ├─ Function: quota_consume_v1  (write-capable)
       └─ Function: quota_read_v1     (read-only)

Application
  ├─ FCALL quota_consume_v1 ...
  └─ FCALL_RO quota_read_v1 ...
```

**Library name is not function name.** `FUNCTION LOAD` returns the library name; `FCALL` takes a **registered function name**, without specifying the library name first. Function names must be unique across the relevant Redis Function registry; you cannot register two functions with the same name in different libraries and expect `FCALL` to disambiguate them.

Naming choices:

- Library `quota_lib_v1`: artifact grouping one domain area's logic.
- Functions `quota_consume_v1` and `quota_read_v1`: stable APIs called by clients.
- Include versions in names when incompatible APIs must run side-by-side.
- Do not hide names or rely on load order to distinguish colliding function names.

When a library is replaced, every function belonging to that library is updated to the new library's code; it is **not** a per-function patch mechanism that keeps old functions automatically.

## 4. FUNCTION LOAD: Syntax and Validity Rules

### 4.1. Syntax

```redis
FUNCTION LOAD [REPLACE] function-code
```

This is a **Redis 7.0+** command. `function-code` is the full library code, starting with a header declaration (*shebang*):

```lua
#!lua name=my_library
redis.register_function("hello_v1", function(keys, args)
    return "hello"
end)
```

Characteristics:

1. **The first line** must declare the engine and library name via `#!lua name=...`.
2. A library needs **at least one** function registered via `redis.register_function`.
3. Redis compiles and loads the source when `FUNCTION LOAD` runs.
4. On success, `FUNCTION LOAD` returns **the library name**, e.g., `my_library`.
5. If a library with the same name already exists and `REPLACE` is omitted, the command returns an error.
6. If any function name collides with a function in a different library, loading fails **even with `REPLACE`**.
7. On syntax errors, unsupported engines, or zero registered functions, Redis rejects loading the library.

Empty library example:

```redis
FUNCTION LOAD "#!lua name=empty_lib"
```

fails because no functions were registered. Unlike creating an empty namespace to populate later, Redis Functions deploy **as complete libraries**.

### 4.2. Two Ways to Call redis.register_function

Short form:

```lua
redis.register_function("ping_v1", function(keys, args)
    return "pong"
end)
```

Named-table form with description and flags:

```lua
redis.register_function{
    function_name = "ping_read_v1",
    callback = function(keys, args)
        return "pong"
    end,
    flags = { "no-writes" },
    description = "Returns pong without writing data"
}
```

The second form is required when registering **read-only** functions callable via `FCALL_RO`. `description` aids library tracking and inspection in `FUNCTION LIST`.

## 5. Complete Example Library: Usage Quota Limiting

Suppose each tenant has remaining API calls stored in a Redis String. Two operations are needed:

- `quota_consume_v1`: deducts an amount if sufficient quota remains, preventing negative numbers.
- `quota_read_v1`: reads remaining quota without writing.

Design a library `quota_lib_v1` as follows. In real projects, keep the **full, intact** content in a source file `quota_lib_v1.lua` under version control.

```lua
#!lua name=quota_lib_v1

local MAX_QUOTA = 1000000000
local MAX_CONSUME = 1000000

local function positive_integer(raw)
    local n = tonumber(raw)
    if not n or n ~= math.floor(n)
       or n <= 0 or n > MAX_CONSUME then
        return nil
    end
    return n
end

local function quota_consume(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply("expected 1 key and 1 amount")
    end

    local amount = positive_integer(args[1])
    if not amount then
        return redis.error_reply("amount must be a positive integer")
    end

    -- Read only; no writes performed yet.
    local raw = redis.call("GET", keys[1])
    if not raw then
        return redis.error_reply("quota key missing")
    end

    local current = tonumber(raw)
    if not current or current ~= math.floor(current)
       or current < 0 or current > MAX_QUOTA then
        return redis.error_reply("quota is not a valid integer")
    end

    if current < amount then
        -- 0 = reject deduction, keep quota unchanged.
        return {0, current}
    end

    -- Write only after validation passes.
    local updated = redis.call(
        "DECRBY", keys[1], tostring(amount))
    -- 1 = deducted successfully.
    return {1, updated}
end

local function quota_read(keys, args)
    if #keys ~= 1 or #args ~= 0 then
        return redis.error_reply("expected 1 key, no arguments")
    end
    return redis.call("GET", keys[1])
end

redis.register_function{
    function_name = "quota_consume_v1",
    callback = quota_consume,
    description = "Deduct usage count if sufficient quota remains"
}

redis.register_function{
    function_name = "quota_read_v1",
    callback = quota_read,
    flags = { "no-writes" },
    description = "Read current quota"
}
```

### 5.1. Why Does the Example Validate Before Writing?

A Redis function runs without commands from other clients interleaving, yet **has no automatic rollback if a runtime error happens after a write**. This example issues only **one write command (`DECRBY`)** after checking key count, argument count, integer ranges, key state, and balance.

The 0 to 1 billion cap is an **illustrative business assumption** to keep Lua numbers inside exact arithmetic bounds. Never reuse this arbitrary cap for money, large 64-bit counters, or unbounded point balances without dedicated numeric design.

### 5.2. Loading Code via redis-cli

In a shell supporting `<` with a UTF-8 file `quota_lib_v1.lua` holding the full example:

```bash
redis-cli -x FUNCTION LOAD < quota_lib_v1.lua
```

`-x` makes `redis-cli` read from **standard input** and pass it as the last command argument. On success, the output is:

```text
"quota_lib_v1"
```

On Windows PowerShell, redirection syntax and byte/encoding handling differ from POSIX shells; use a Redis client's `FUNCTION LOAD` API or a deployment step sending **the entire file content**. Never copy only a few `redis.register_function` lines while dropping the shebang.

**Operational note:** `FUNCTION LOAD` is a deployment action typically run by an admin pipeline with proper ACLs—**not** something executed repeatedly on every Java API request.

### 5.3. Inspecting Loaded Libraries

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1
```

Returns library metadata and registered functions. To inspect the loaded code:

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1 WITHCODE
```

`WITHCODE` includes the source code in the reply, so use it only with authorized operators and secure log channels. If the code ever held secrets (which must be avoided), returning source via `WITHCODE` could leak them.

## 6. FCALL: Calling Function Names Without Sending Lua Code

Syntax:

```redis
FCALL function numkeys [key [key ...]] [arg [arg ...]]
```

The following example assumes the library is already loaded:

```redis
SET demo:fn:{tenant42}:quota 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
GET demo:fn:{tenant42}:quota
```

Expected output:

```text
SET   -> OK
FCALL -> [1, 7]
GET   -> "7"
```

In this example:

- `quota_consume_v1`: the **function** name, not the library name.
- `1`: number of **Redis keys** passed to the function.
- `demo:fn:{tenant42}:quota`: key name inside `keys`.
- `3`: ordinary argument in `args`, the amount to deduct.
- `{tenant42}`: Redis Cluster **hash tag** in the key name, not a Lua parameter.

After the first call, try:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 20
```

The function returns `[0, 7]` without deducting because only 7 remains. Passing amount `0` or a non-integer string returns a Redis validation error.

### 6.1. numkeys Is Not "Total Argument Count"

Compare:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
FCALL quota_consume_v1 0 demo:fn:{tenant42}:quota 3
```

The first call has `numkeys=1`, so:

```text
keys[1] = "demo:fn:{tenant42}:quota"
args[1] = "3"
```

The second call declares `numkeys=0`, turning every remaining token into **ordinary arguments**:

```text
keys    = {}
args[1] = "demo:fn:{tenant42}:quota"
args[2] = "3"
```

Our sample function rejects that because it expects one key and one arg. Never synthesize key names inside a callback from strings passed in `args`: Redis requires **every accessed key to be declared explicitly as a key argument**, especially in Redis Cluster.

### 6.2. Multi-Key Functions

An example call to a two-key balance-transfer function looks like:

```redis
FCALL transfer_v1 2 account:{tenant42}:A account:{tenant42}:B 30
```

Inside the corresponding callback:

```text
keys[1] = "account:{tenant42}:A"
keys[2] = "account:{tenant42}:B"
args[1] = "30"
```

This is purely a **call-syntax example** for `transfer_v1`, not a function registered in the library above. Do not run this command without deploying a matching function. On Redis Cluster, involved keys must satisfy **same hash slot** rules; here they share a hash tag for illustration.

### 6.3. Functions Receive Lua Tables, Not EVAL's Global KEYS/ARGV

With `EVAL`, Lua code normally references global `KEYS` and `ARGV` tables. In Redis Functions, **callbacks are invoked with two parameters**:

```lua
local function example(keys, args)
    return redis.call("GET", keys[1])
end
```

If you copy `EVAL` code into a library while leaving `KEYS[1]` or `ARGV[1]` inside the callback, update them to `keys[1]`/`args[1]`. Never assume `EVAL` globals map automatically inside function callbacks.

## 7. FCALL_RO: Calling Read-Only Functions

To run a function via `FCALL_RO`, register it with the **`no-writes`** flag and execute only allowed read commands:

```lua
redis.register_function{
    function_name = "quota_read_v1",
    callback = quota_read,
    flags = { "no-writes" }
}
```

Call:

```redis
FCALL_RO quota_read_v1 1 demo:fn:{tenant42}:quota
```

If 7 remains, the reply is `"7"` from `GET`. Read-only functions can also be called via `FCALL`, yet `FCALL_RO` declares intent clearly and enables querying read-only replicas under suitable configs.

### 7.1. How "no-writes" Protects Execution

- Functions **without** `no-writes` are treated as potentially writing and cannot be invoked with `FCALL_RO`.
- Functions **with** `no-writes` are forbidden from running data-mutating commands during execution.
- `FCALL_RO` does not magically turn a writing function read-only; you must revise the code and registration flags.
- Reading from a replica can observe data **older than the primary** due to replication lag; "read-only" does not mean "strongly consistent."

Testing an invalid call:

```redis
FCALL_RO quota_consume_v1 1 demo:fn:{tenant42}:quota 1
```

Redis rejects it because `quota_consume_v1` lacks `no-writes`. Never try to bypass this check by tagging a genuinely writing function with `no-writes`.

### 7.2. Other Flags

Redis supports additional **script/function flags** such as `no-writes`, `allow-stale`, `allow-oom`, `no-cluster`, and cluster-related options depending on version. Never enable flags based on their names alone: each flag relaxes or alters server safety checks and may be unsafe for your workload.

For this lesson, `no-writes` is the essential flag to master. For functions needing to run on disconnected replicas or during out-of-memory conditions, study the version's flags documentation and evaluate consistency/write consequences separately; never slap the same flags onto every function.

## 8. Reply Types and Error Handling in FCALL

`FCALL` output depends on **what the Lua callback returns** and how Redis encodes it to RESP. Common cases:

| Lua return | Typical Redis reply | Note |
| --- | --- | --- |
| `return "hello"` | String | Read using client encoding |
| `return 7` | Integer | Fits supported integer counters |
| `return {1, 7}` | Two-element Array | Client preserves positional order |
| `return redis.call("GET", key)` | String or null if missing | Never coerce null arbitrarily to `0` |
| `return redis.error_reply("message")` | Redis error | Distinguish validation errors from infra errors |

A properly loaded and named function can still **fail at call time**:

- Missing or mistyped arguments, e.g., non-integer amount.
- Key holds an unexpected Redis type.
- Caller ACL forbids commands/keys accessed by the function.
- Function bug or bad command parameters.
- Server I/O errors, OOM, timeouts, or failover.
- Client calls a function not yet loaded on the serving node.

Returning `{0, current}` in the quota example is a **valid business rejection**, not a Redis error. Callers must separate three outcomes: **applied successfully**, **business condition rejected**, and **unknown outcome due to infrastructure error**.

### 8.1. A Lost Reply Does Not Mean the Command Never Ran

If `FCALL quota_consume_v1 ... 3` deducted quota from 10 down to 7 and the reply dropped, a client retry will deduct again from 7 down to 4. Both calls ran atomically and accurately per function code, yet the business request was charged **twice**.

`FCALL` does not automatically provide "exactly once." For billing, loyalty points, voucher issuance, or strict limits, use a **stable `requestId`** with atomic receipt/dedup tracking or an authoritative store with unique constraints and ledgers. Durable library loading does not prevent call replays.

## 9. Meaning of Atomicity and Rollback Limits

Redis runs a function server-side so other clients' commands **cannot interleave** while the callback executes. Thus a function reading quota and deducting if sufficient preserves the invariant "never drop negative because two clients both read 7," without splitting `GET` and `DECRBY` into two round trips.

However, if a function succeeds on a write and then hits a runtime error on a later command, Redis **does not undo earlier writes**. This behavior matches Lua `EVAL` and `MULTI`/`EXEC` transactions.

### 9.1. Demonstrating a Post-Write Error

An **intentionally failing** function for learning in test Redis:

```lua
#!lua name=partial_demo_lib
redis.register_function("partial_demo_v1", function(keys, args)
    redis.call("SET", keys[1], "hello")
    -- LPUSH on a String causes WRONGTYPE.
    return redis.call("LPUSH", keys[1], "item")
end)
```

Once this sample library is loaded:

```redis
DEL demo:fn:partial
FCALL partial_demo_v1 1 demo:fn:partial
GET demo:fn:partial
```

`FCALL` returns `WRONGTYPE`, yet `GET` afterward returns `"hello"`: `SET` executed and did not roll back. **Never deploy business functions assuming exceptions restore pre-call data.**

### 9.2. How to Reduce Partial-Write Risk

1. Validate `keys`/`args` counts, types, and input bounds.
2. Read all needed keys and check Redis types and conditions before writing.
3. Verify min/max rules, overflows, missing keys, and TTLs before write commands.
4. When multiple writes are needed, minimize remaining runtime failure probability through clean design and fault-injection tests.
5. Plan idempotency/reconciliation in case Redis fails or the client loses visibility.

Pre-write validation **reduces risk**, without turning Lua into an undo-logged transaction or a distributed transaction across external databases.

## 10. FUNCTION LOAD REPLACE and Library Update Lifecycle

A deployed library may need bug fixes or new functions. Redis does not support patching one single function inside an existing library by sending a few lines; the management unit is **the entire library**.

```redis
FUNCTION LOAD REPLACE function-code
```

`REPLACE` swaps out the library **sharing that name** with the new body. If the new source omits a previously existing function, callers invoking the removed function fail with **function not found**. If the new source alters parameter meanings under the same function name, older clients suffer business bugs.

### 10.1. Quota Update Example

Suppose `quota_lib_v1` originally held:

```text
quota_consume_v1(keys, args)
quota_read_v1(keys, args)
```

The team wants to add `quota_reset_v1`. The file passed to `FUNCTION LOAD REPLACE` must register **all three functions**:

```lua
#!lua name=quota_lib_v1

-- Definitions for quota_consume_v1 and quota_read_v1
-- must remain intact with compatible contracts.

-- Illustrating only the new function signature, not a full deployable file:
local function quota_reset(keys, args)
    -- Actual validation and update defined by production version.
    return redis.error_reply("not implemented")
end

redis.register_function("quota_reset_v1", quota_reset)
```

**This snippet only illustrates the versioning requirement**—never use it verbatim to `REPLACE` a live library, since it **omits** the two existing functions and leaves the new one unimplemented. Real deployments must package a complete, reviewed, tested build artifact.

### 10.2. REPLACE Is Not Data Migration

`FUNCTION LOAD REPLACE` swaps code in the registry; it does not automatically:

- Convert Redis keys from Strings to Hashes.
- Rename old fields to new fields.
- Handle Java requests still using older argument contracts.
- Compensate failed prior transactions.
- Validate that all existing keys match the new schema.

If data formats change, design explicit migrations, dual-read/write compatibility during transitions, and verifiable rollbacks.

### 10.3. Same Library Name vs. Side-by-Side Versions?

| Strategy | Pros | Risks |
| --- | --- | --- |
| `FUNCTION LOAD REPLACE` same library | Fewer names; fits compatible fixes | Every client sees the new code immediately; breaking changes hit widely |
| Create `quota_lib_v2` with `quota_consume_v2` | Runs v1/v2 concurrently to shift traffic | Extra work managing two APIs and compatible data |
| Delete v1 then load v2 | Fewer libraries | Downtime window where function is missing; disruption risk |

**Never register the same function name across two different libraries** trying to run side-by-side: Redis enforces unique function names in the registry. For parallel versions, pick distinct function names like `quota_consume_v2`.

## 11. FUNCTION LIST and FUNCTION STATS: Knowing What Code Is Running

### 11.1. FUNCTION LIST

```redis
FUNCTION LIST
FUNCTION LIST LIBRARYNAME quota_lib_v1
FUNCTION LIST LIBRARYNAME "quota_*"
FUNCTION LIST LIBRARYNAME quota_lib_v1 WITHCODE
```

Meaning:

- `FUNCTION LIST`: lists loaded libraries/functions.
- `LIBRARYNAME pattern`: filters libraries by name pattern.
- `WITHCODE`: includes library source code.

Metadata typically includes:

| Field | Contents |
| --- | --- |
| `library_name` | Library name |
| `engine` | Engine, usually `LUA` |
| `functions` | List of function names, descriptions, and flags |
| `library_code` | Source code when `WITHCODE` is requested |

`FUNCTION LIST` helps before and after deployment to confirm **the right library, functions, and flags**. Do not treat "the server supports Lua" as sufficient: Functions must be loaded and registered before Java invokes `FCALL`.

### 11.2. FUNCTION STATS

```redis
FUNCTION STATS
```

Returns statistics about engines and currently executing functions:

- `running_script`: info on the function executing right now, or null if idle.
- `engines`: per-engine counts of libraries and functions.
- When a function is running, details may include name, command, and elapsed `duration_ms`.

`FUNCTION STATS` **is not a history of all `FCALL` invocations** and does not replace latency metrics or app logs. For very short functions, repeated `FUNCTION STATS` polls may simply show nothing running; that is normal.

### 11.3. When a Function Is Not Found

If you call:

```redis
FCALL quota_consume_v2 1 demo:fn:{tenant42}:quota 1
```

while only `quota_consume_v1` exists, Redis reports that the function does not exist. Troubleshooting steps:

1. Run `FUNCTION LIST` on the **exact Redis node the client connects to**.
2. Verify whether that function/version has been released.
3. Check startup scripts, failover, wrong environment, or incomplete Cluster node deployment.
4. If missing, **deploy the library properly** before enabling traffic.

Never fix missing-function errors by making every API request auto-run `FUNCTION LOAD REPLACE`: that creates version races, overhead, and unnecessary admin privileges.

## 12. FUNCTION DELETE and FUNCTION FLUSH: Two Very Different Risk Levels

### 12.1. FUNCTION DELETE

```redis
FUNCTION DELETE quota_lib_v1
```

Deletes **one library and all functions it registered**. It **never deletes Redis data keys** accessed by those functions.

After deleting `quota_lib_v1`:

- `FCALL quota_consume_v1 ...` fails because the function was removed.
- `GET demo:fn:{tenant42}:quota` still reads the data key as before.
- Any Java client still calling the old function breaks on its next invocation.

Before running `DELETE`, verify zero application versions still depend on that library and keep artifacts ready in case recovery is needed.

### 12.2. FUNCTION FLUSH

```redis
FUNCTION FLUSH
FUNCTION FLUSH SYNC
FUNCTION FLUSH ASYNC
```

`FUNCTION FLUSH` deletes **all libraries and all functions** on the target Redis instance. `SYNC`/`ASYNC` control how cleanup proceeds where supported; neither narrows the scope to a single library.

| Command | Scope | When to consider |
| --- | --- | --- |
| `FUNCTION DELETE quota_lib_v1` | One library | Retiring a confirmed unused version |
| `FUNCTION FLUSH` | **All libraries** | Isolated test environments or special ops procedures |
| `SCRIPT FLUSH` | `EVAL`/`EVALSHA` script cache | Does not replace `FUNCTION FLUSH` |

**Never run `FUNCTION FLUSH` to fix a missing single library**, especially on a Redis shared by multiple services. Other applications immediately lose their functions and suffer cascading `FCALL` failures.

### 12.3. What Is FUNCTION KILL?

```redis
FUNCTION KILL
```

Attempts to stop a currently running function, though Redis permits safe termination only when the function **has not modified the dataset** during the current execution. Once writes occur, Redis cannot use `FUNCTION KILL` to roll back those writes.

When a function hangs:

1. Inspect status via `FUNCTION STATS` or equivalent operational telemetry.
2. Assess whether the function may already have written data.
3. Run `FUNCTION KILL` only under Redis-permitted conditions.
4. Avoid extreme measures that risk data loss (such as ungraceful server shutdown) unless part of an approved incident plan.

**Having `KILL` is no excuse for writing multi-minute functions.** Keep functions short so Redis is never blocked for long.

## 13. FUNCTION DUMP and FUNCTION RESTORE: Backing Up Libraries

To archive or transfer loaded functions, Redis provides:

```redis
FUNCTION DUMP
FUNCTION RESTORE serialized-value [FLUSH | APPEND | REPLACE]
```

### 13.1. What Does FUNCTION DUMP Return?

`FUNCTION DUMP` returns a **serialized binary payload** of **all Function libraries**—not a Redis key list, not JSON, and not an array of function names.

Use a **binary-safe** Redis client or backup tool. Never copy binary output through terminal text or clipboards expecting every byte to survive intact.

`FUNCTION DUMP` does not replace backups of Redis String/Hash/Stream datasets. Conversely, restoring a dataset backup into a new environment also requires ensuring the matching function libraries are present.

### 13.2. Three RESTORE Policies

| Policy | Behavior | Risk |
| --- | --- | --- |
| `APPEND` (default) | Adds libraries to existing registry; errors on name collision | Must guarantee no collisions |
| `FLUSH` | Clears all existing libraries before restoring | Very dangerous on shared Redis |
| `REPLACE` | Adds libraries from payload, overwriting same-named libraries | Still subject to cross-library function name collisions |

Do not confuse `FUNCTION RESTORE` with:

```redis
RESTORE key ttl serialized-value
```

Standard `RESTORE` restores **one Redis key** from `DUMP` output; `FUNCTION RESTORE` restores **function libraries** from `FUNCTION DUMP` output. Formats and targets are completely distinct.

### 13.3. What Constitutes a Reliable Backup?

Maintain at least:

- Versioned, tested Lua source code and release artifacts.
- Expected library/function inventories per environment.
- RDB/AOF backups matching Redis recovery requirements.
- If using `FUNCTION DUMP`, safely stored binary payloads verified via test restores in staging.
- A re-deployment procedure to load all libraries when provisioning a fresh Redis instance.

Never let recovery depend on "the old server still being alive to run `FUNCTION LIST WITHCODE`": the server may be completely gone precisely when you need the backup most.

## 14. Persistence, Restarts, and Replication

### 14.1. Functions Are Managed Alongside Redis Data

Unlike `EVALSHA`'s script cache, function libraries participate in Redis persistence and replication and survive restarts/failovers when persistence is configured and operated properly.

Still, keep guarantees separate:

| Scenario | What to remember |
| --- | --- |
| Redis restarts from matching RDB/AOF | Libraries recover alongside Redis state |
| Primary loads a library | Replicas receive library updates via Redis replication |
| Failover | Depends on whether the replica received both data and libraries |
| Cache-only Redis without persistence | Libraries can disappear if the instance is recreated |
| Fresh instance provisioned from scratch | Must deploy libraries before APIs invoke them |

A successful `FUNCTION LOAD` reply **does not prove the library is already present on every node or backup simultaneously**. Verify deployment across topology and durability targets.

### 14.2. Startup Readiness

Suppose a Java app depends on `quota_consume_v1`. At startup:

- Verify Redis is reachable and runs a version supporting Functions.
- Confirm required functions are deployed via an authorized check, such as `FUNCTION LIST` in deployment tooling or a properly scoped health check.
- Distinguish **missing library** from **Redis unreachable**.
- Do not open traffic to endpoints requiring Functions until the library is ready.

When Redis serves solely as an ephemeral cache where Functions may need re-loading, run a bootstrap/deployment job beforehand rather than letting live API requests race to create libraries.

## 15. Redis Cluster: Same Slot and Multi-Node Deployment

### 15.1. Key Access Must Be Explicit

In Redis Functions, **every key a function touches must be passed via `FCALL`'s key arguments**—never generated dynamically from `args` or read from stored Redis values to access undeclared keys silently.

Bad design example:

```lua
-- Avoid: keys[1] is just a tenant ID; key name is synthesized.
local generated = "quota:" .. args[1]
return redis.call("GET", generated)
```

Better example:

```lua
-- Client already passed key name in numkeys/key arguments.
return redis.call("GET", keys[1])
```

Redis needs involved keys for routing, hash-slot validation, and access enforcement. Especially in Cluster, never "hide" key names inside ordinary parameters.

### 15.2. Multiple Keys Must Satisfy Slot Rules

A function accessing two keys:

```redis
FCALL transfer_v1 2 balance:{tenant42}:A balance:{tenant42}:B 30
```

Both keys share hash tag `{tenant42}`, landing in the same slot. Meanwhile:

```redis
FCALL transfer_v1 2 balance:{tenant42}:A balance:{tenant99}:B 30
```

uses different tags and violates same-slot rules for multi-key Redis Cluster transactions/functions.

Never collapse **all tenants** into one shared tag just to simplify writing functions: that concentrates traffic on one slot/node and undermines sharding.

### 15.3. Load Libraries onto Every Needed Primary

In Redis Cluster, loading a function library on one node **does not guarantee other primary nodes hold that library**. Deploy to all relevant masters/primaries using cluster-aware tooling or rollout scripts, then verify every node.

Redis docs show running commands across all primaries via `redis-cli` cluster support, yet in production ensure the full source reaches every node under proper ACLs.

```text
Primary 1: quota_lib_v1 loaded
Primary 2: quota_lib_v1 loaded
Primary 3: quota_lib_v1 loaded
Replicas: receive copies via replication
```

If only Primary 1 holds the library, an `FCALL` routed to Primary 2 fails with "function not found" even while health checks on Primary 1 pass.

## 16. Safe Release Strategy: v1 → v2

A practical workflow for new libraries or major changes:

### Step 1 — Define the Contract

Document:

- Function names and exact meaning of each `keys`/`args` slot.
- Redis type, data schema, and TTL of every key.
- Return types and business rejection codes.
- Write effects, min/max bounds, and missing-key behavior.
- Read-only, cluster slot, idempotency, and ACL requirements.

Do not wait until Java crashes in testing to decide whether `0` in an array means rejection or success.

### Step 2 — Test in an Isolated Environment

Test `FUNCTION LOAD` on a test Redis, seed sample keys, and verify both success and failure `FCALL` cases. Check:

- `FCALL_RO` for read-only functions.
- Invalid inputs and wrong key types.
- Concurrent requests on one key.
- Dropped replies and retries with identical `requestId` (if supported).
- Code never writes before validation.

### Step 3 — Deploy Side-by-Side for Breaking Changes

If v2 breaks the contract, create:

```text
quota_lib_v1     → quota_consume_v1
quota_lib_v2     → quota_consume_v2
```

Never register the same function name in both libraries. During transition:

- Legacy apps keep calling v1.
- Test/canary traffic calls v2.
- Data schemas remain read/write compatible while both versions run.

### Step 4 — Load and Verify Every Node

In Cluster, load uniformly across all needed primaries. Then verify `FUNCTION LIST` and run non-destructive probes or read-only checks.

### Step 5 — Shift Traffic Gradually

Monitor errors, latency, call rates, rejection codes, and behavioral diffs. If v2 misbehaves, switch clients back to v1 **provided v1 stayed loaded and data remains compatible**.

### Step 6 — Retire the Old Version

Only after confirming zero clients still need v1, consider:

```redis
FUNCTION DELETE quota_lib_v1
```

If keeping the same library name with `FUNCTION LOAD REPLACE`, ensure every function preserves contract compatibility, backed by a backup and tested rollback plan.

### 16.1. Code Rollback Is Not Always Data Rollback

If v2 wrote data under a new schema or caused an irreversible business side effect, reloading v1 **does not revert data to the old state**. You need reverse migrations, event logs, backups, or compensating flows. Never confuse "redeploying the old function" with "undoing every `FCALL` run by the new function."

## 17. Java Client: Calling Functions with Jedis

Jedis supports calling Functions via `fcall` and `fcallReadonly` in matching versions. The example below uses `fcall(String, List<String>, List<String>)` from modern Jedis; the app assumes `quota_lib_v1` was deployed beforehand.

```java
import java.util.List;
import redis.clients.jedis.JedisPooled;

public final class QuotaFunctionClient {

    public static void main(String[] args) {
        String key = "demo:fn:{tenant42}:quota";

        try (JedisPooled jedis = new JedisPooled("localhost", 6379)) {
            // Demo key only. Function was deployed beforehand.
            jedis.set(key, "10");

            // FCALL quota_consume_v1 1 <key> 3
            Object raw = jedis.fcall(
                "quota_consume_v1",
                List.of(key),
                List.of("3")
            );

            if (!(raw instanceof List<?> values) || values.size() != 2) {
                throw new IllegalStateException("Unexpected function result");
            }

            long applied = ((Number) values.get(0)).longValue();
            long remaining = ((Number) values.get(1)).longValue();

            if (applied == 1L) {
                System.out.println("Applied; remaining = " + remaining);
            } else if (applied == 0L) {
                System.out.println("Rejected; remaining = " + remaining);
            } else {
                throw new IllegalStateException("Unknown status: " + applied);
            }

            // FCALL_RO quota_read_v1 1 <key>
            Object readValue = jedis.fcallReadonly(
                "quota_read_v1",
                List.of(key),
                List.of()
            );

            System.out.println("Current quota = " + readValue);
        }
    }
}
```

`JedisPooled` here uses an unauthenticated local connection solely for demonstration. Production requires proper URIs, ACLs/passwords, TLS, timeouts, and pool tuning.

Notes:

1. `List.of(key)` is the Redis key list. Its size sets `numkeys`; the client handles protocol framing.
2. `List.of("3")` is the ordinary arguments list, separate from keys.
3. `fcallReadonly` maps to `FCALL_RO` and works only for functions flagged `no-writes`.
4. Callback return `{1, remaining}` decodes to an array/list; check exact element types for your Jedis/RESP version.
5. `fcall` can throw exceptions on validation or Redis errors; never assume every exception means "quota was not deducted."

### 17.1. Schema/Library Setup Belongs in Migrations

Function libraries are application dependencies. Never make `QuotaFunctionClient.main` call `functionLoadReplace` right before `fcall` on every boot when multiple instances might deploy conflicting versions.

A deployment pipeline should:

1. Read the reviewed Lua artifact preserving UTF-8 and the shebang.
2. Execute `FUNCTION LOAD` for the new version or planned `REPLACE`.
3. Verify `FUNCTION LIST` across all target nodes.
4. Only afterward start or shift traffic to apps calling the function.

In Jedis, admin APIs like `functionLoad(code)`, `functionLoadReplace(code)`, and `functionList(...)` help build deployment tools, yet **should never be exposed to live request paths**.

## 18. Idempotency: FUNCTION Does Not Automatically Prevent Replays

Suppose an API request carries ID `request-901` to deduct 3 quota units. If the application sends:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
```

Redis executes cleanly, the reply drops, the request retries, and **3 more units are deducted**. The non-negative quota check still held, yet the business invariant "each request charges at most once" was violated.

### 18.1. A Stable Event/Request ID Is Needed

A newer version can add marker checking:

```text
KEYS:
  quota key
  request marker key (must be declared explicitly)

ARGV:
  request ID
  amount
  payload fingerprint

If request already completed with identical fingerprint:
    return previous result without deducting again.
If request ID matches yet payload differs:
    return error.
If request is new:
    validate quota and keys;
    write mutation and marker inside the same Function scope;
    return result.
```

This is a **design sketch**, not an implemented function. Real implementation requires:

- Checking all key types, values, TTLs, OOM risks, and error paths **before writing**.
- Remembering Functions do not roll back if a late write fails.
- Accounting for marker TTL expiry allowing the same request ID to replay later.
- Keeping quota and marker keys in the same Redis Cluster slot.
- Reconciling markers and quota across failovers/persistence windows.

When points/quotas involve money or critical operations, rely on a durable data store and **ledger/idempotency records** with appropriate guarantees.

## 19. Monitoring Latency, Runtime, and Errors

Redis Functions bring logic close to data, yet each call runs on the server and blocks other Redis commands for its duration. A slow function severely degrades throughput and latency.

### 19.1. Metrics to Observe

| Metric | Goal |
| --- | --- |
| `FCALL` QPS by function name | Spot hot functions and load per business flow |
| P50/P95/P99 latency | Detect slow functions and request impact |
| Validation/runtime error counts | Separate bad inputs from server-side bugs |
| `FUNCTION STATS` | Diagnose long-running active functions |
| Retries/timeouts | Spot duplicate-processing risks |
| "Function not found" counts | Catch incomplete node deploys or version drift |
| Library/function counts from `FUNCTION LIST` | Detect drift across primaries |
| Insufficient-quota counts and business rejections | Monitor normal domain rejection rates |

Never attach high-cardinality labels like request ID, user ID, or raw payloads to metrics. Restrict log access for sensitive data and keep secrets out of Lua source/`WITHCODE` output.

### 19.2. Never Use Functions for Long Tasks

Avoid writing:

```lua
local function process_everything(keys, args)
    -- Anti-pattern: looping millions of times, blocking for hours.
    for i = 1, 10000000 do
        -- ...
    end
end
```

While a function occupies the server, other clients wait. An application timeout **does not automatically cancel a running function**. To process millions of events, break work into batches using Streams/consumers and checkpoints rather than stuffing everything into one `FCALL`.

### 19.3. Distinguishing Lua Errors from Operational Errors

| Symptom | Possible cause | Investigation |
| --- | --- | --- |
| `unknown command FUNCTION LOAD` | Redis too old or environment disables Functions | `INFO server` and capabilities |
| `Library already exists` | Already loaded with same name, missing `REPLACE` | `FUNCTION LIST`, check versions |
| Function name collision across libraries | Non-unique function namespace | Rename/version |
| `Function not found` | Not loaded, `DELETE`/`FLUSH` ran, or wrong node | `FUNCTION LIST` on each node |
| `FCALL_RO` rejected | Function lacks `no-writes` | Check flags and source |
| `CROSSSLOT` | Multi-slot keys in Redis Cluster | Verify key arguments and hash tags |
| `WRONGTYPE` in callback | Key holds unexpected schema | Check types/validate before writes |
| Redis timeout on `FCALL` | Slow function, network issue, or overloaded server | Latency, stats, metrics |
| Legacy clients break after library update | Breaking change or removed function | Roll back deploy / migration plan |
| Function missing after failover | Lagged replication/persistence/deploy | Check topology and backups |

## 20. Repeatable Integration Tests

These scenarios assume library `quota_lib_v1` is loaded on a **test Redis**. Use only `demo:fn:...`; run `FUNCTION DELETE` or `FLUSH` solely in isolated instances, never on shared Redis servers.

### 20.1. Case A — Correct Library Loaded

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1
```

Expect `quota_lib_v1` with `quota_consume_v1` and `quota_read_v1`, the latter carrying the `no-writes` flag.

### 20.2. Case B — Successful Quota Deduction

```redis
SET demo:fn:{tenant42}:quota 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
GET demo:fn:{tenant42}:quota
```

Expect `FCALL` to return `[1,7]` and `GET` to return `"7"`.

### 20.3. Case C — Insufficient Quota

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 20
GET demo:fn:{tenant42}:quota
```

Expect `[0,7]` following Case B; key remains `"7"`.

### 20.4. Case D — Invalid Arguments

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota xyz
FCALL quota_consume_v1 0 demo:fn:{tenant42}:quota 3
```

Expect errors for invalid amount or wrong key/arg counts; quota stays untouched in these validation branches.

### 20.5. Case E — `no-writes`

```redis
FCALL_RO quota_read_v1 1 demo:fn:{tenant42}:quota
FCALL_RO quota_consume_v1 1 demo:fn:{tenant42}:quota 1
```

Expect the first call to return `"7"`; the second is rejected by the server because the function can write.

### 20.6. Case F — Wrong Redis Key Type

```redis
DEL demo:fn:{tenant42}:wrong
HSET demo:fn:{tenant42}:wrong value 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:wrong 2
```

Expect `GET` inside the callback to return `WRONGTYPE` before any `DECRBY`, leaving zero partial writes from the sample function.

### 20.7. Case G — Non-Existent Function

```redis
FCALL quota_missing_v1 0
```

Expect Redis to report function not found. Never run `FUNCTION LOAD` in the request path to "auto-heal" that error.

### 20.8. Case H — Concurrent Requests

Set quota to `10`, then have two workers concurrently send:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 7
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 7
```

Expect when **each command executes once**, one call returns `[1,3]` and the other returns `[0,3]`. Which worker succeeds can vary; final quota is **3**, never negative.

### 20.9. Case I — Lost Reply and Retry

After quota is deducted, simulate a network drop so the client misses the reply and resends the same `FCALL`. Expect that if both execute and enough quota remains, **it deducts twice**. This test confirms the need for dedicated idempotency, not a flaw in Redis atomicity.

### 20.10. Case J — Backup Restore and Release

On test Redis:

1. Save the Lua code and verify names/flags.
2. `FUNCTION DUMP` to a binary-safe payload or keep a verified Git artifact.
3. Spin up a fresh test Redis and run `FUNCTION LOAD`/`FUNCTION RESTORE` per process.
4. Check `FUNCTION LIST` for both functions.
5. Test `FCALL_RO` and `FCALL` on demo keys.

Never run `FUNCTION FLUSH`/`RESTORE FLUSH` on a Redis serving other apps just to test lifecycle commands.

## 21. Self-Check Exercises

### Exercise 1 — Library vs. Function

A library named `billing_lib_v1` registers function `billing_check_v1`. Does a client run:

```redis
FCALL billing_check_v1 0
```

or `FCALL billing_lib_v1 0`?

**Answer:** Call by **function name**, i.e., `billing_check_v1`. `billing_lib_v1` is the library artifact name used for administration.

### Exercise 2 — Shebang

Library code starts with `redis.register_function(...)` without `#!lua name=...`. Is it valid for `FUNCTION LOAD`?

**Answer:** No. Redis requires the shebang declaring engine and library name at the very top of the source.

### Exercise 3 — No Registered Functions

`FUNCTION LOAD` is sent with only `#!lua name=empty_lib` and some local variables, registering no functions. What happens?

**Answer:** Redis rejects it because a library must register at least one function.

### Exercise 4 — numkeys

```redis
FCALL reserve_v1 2 quota:{x}:a quota:{x}:b 5
```

What does the callback receive?

**Answer:** `keys[1]` and `keys[2]` are the two key names; `args[1]` is the string `"5"`. The `2` is not the count of ordinary arguments.

### Exercise 5 — FCALL_RO

A function uses `GET` without writing, yet was registered merely with `redis.register_function("read_v1", callback)`. Can it be called with `FCALL_RO`?

**Answer:** By default it is assumed capable of writing; add `flags={"no-writes"}` to invoke via `FCALL_RO`.

### Exercise 6 — Atomicity

A function executes `SET x a` then hits `WRONGTYPE` on `LPUSH x b`. Does Redis roll back `SET`?

**Answer:** No. Functions execute in isolation, yet do not undo writes that succeeded before an error.

### Exercise 7 — REPLACE

`quota_lib_v1` previously registered `quota_consume_v1` and `quota_read_v1`. A new file registers only `quota_read_v1` and uses `FUNCTION LOAD REPLACE`. What is the warning?

**Answer:** `quota_consume_v1` is dropped from the library; clients calling it will fail. Always redeploy the **full** set of functions to keep.

### Exercise 8 — DELETE vs. FLUSH

You want to remove only `quota_lib_v1`. Should you use `FUNCTION DELETE quota_lib_v1` or `FUNCTION FLUSH`?

**Answer:** `FUNCTION DELETE quota_lib_v1`. `FUNCTION FLUSH` deletes all libraries/functions and disrupts other applications.

### Exercise 9 — DUMP and RESTORE

What payload does `FUNCTION DUMP` return? Can it be passed directly to `RESTORE key ttl value`?

**Answer:** It is a **binary serialization payload of function libraries**; use `FUNCTION RESTORE`, not `RESTORE` which is for Redis keys.

### Exercise 10 — APPEND, FLUSH, REPLACE

When `FUNCTION RESTORE` omits a policy, what is the default? Which option risks wiping all existing libraries?

**Answer:** Default is `APPEND`. `FLUSH` deletes all existing libraries prior to restoring.

### Exercise 11 — Cluster

A library is loaded onto one primary, yet other primaries lack it. What happens to `FCALL` routed to a primary missing the library?

**Answer:** It fails with function not found. Deploy and verify across every primary that can receive calls.

### Exercise 12 — Retries

An `FCALL` deducted quota, then the client timed out and retried. The function is atomic—does that guarantee it deducts only once?

**Answer:** No. Atomicity is not idempotency. You need a request ID and business-level duplicate handling.

### Exercise 13 — FUNCTION KILL

A function wrote data and then hung in subsequent logic. Can `FUNCTION KILL` roll back those writes?

**Answer:** No. Redis refuses to kill a function that has modified the dataset in the current run and provides no automatic rollback.

### Exercise 14 — Java

Jedis receives `fcall("quota_consume_v1", List.of(key), List.of("3"))`. Why not pass the key inside `List.of("3", key)` instead of the key list?

**Answer:** Redis must separate key names from ordinary arguments for routing, slot validation, and passing to the callback. Keys must be placed explicitly in the keys list.

## 22. Pre-Production Checklist for Deploying Redis Functions

- [ ] Redis server supports Functions (7.0+) and real topology has been verified.
- [ ] Library begins with `#!lua name=...` on line 1 and registers at least one function.
- [ ] Function names are globally unique with clear namespace and version conventions.
- [ ] `FUNCTION LOAD` runs via deployment/migration pipelines, never per API request.
- [ ] Library name and function name are properly distinguished in `FUNCTION LIST`/`FCALL`.
- [ ] All Redis keys are passed explicitly via `numkeys`/key arguments; no hidden keys built in Lua.
- [ ] Keys shared in a multi-key function satisfy Redis Cluster hash-slot rules.
- [ ] Read-only functions carry `no-writes` and are tested with `FCALL_RO`.
- [ ] Lua validates inputs, key types, numeric bounds, and conditions **before writing**.
- [ ] No assumption that Functions roll back on post-write errors.
- [ ] Clear contracts separate success, business rejection, and infrastructure error responses.
- [ ] Timeouts and retries use request IDs; execution atomicity is not mistaken for exactly-once.
- [ ] Concurrent requests, bad args, missing keys, `WRONGTYPE`, and partial writes are tested.
- [ ] Restarts, failovers, restores, and reloading libraries onto fresh instances are tested.
- [ ] On Redis Cluster, libraries/versions are verified across every relevant primary.
- [ ] Rollout, API compatibility, canary, code rollback, and data migration plans exist.
- [ ] `FUNCTION LOAD REPLACE` is used only with complete artifacts that drop no active functions.
- [ ] `FUNCTION FLUSH` is never run on shared Redis when only one library needs removal.
- [ ] `FUNCTION DUMP`/`RESTORE` uses binary-safe storage rather than plain text.
- [ ] ACLs separate library administration rights from runtime function invocation rights.
- [ ] Functions are short-running with latency metrics and error alerting.
- [ ] Lua source is versioned, tested, reviewed, and safely stored.
- [ ] Durability, replication, persistence, and reconciliation needs are evaluated for critical data.

**Key takeaway:** `FUNCTION LOAD` deploys **a Lua library of registered functions**; `FCALL` invokes functions by **name** with explicit keys/args; `FCALL_RO` is for functions flagged **`no-writes`**. Redis Functions let logic be managed, persisted, and replicated as part of Redis state, yet release and lifecycle still demand care: **`REPLACE` swaps the whole library, `DELETE` removes one library, `FLUSH` wipes every library, and `DUMP`/`RESTORE` back up/restore libraries**. Above all, execution isolation **never replaces rollback, idempotency, or business reconciliation**.

## References

- [Redis — Redis Functions: library model, loading, keys/args, and cluster](https://redis.io/docs/latest/develop/programmability/functions-intro/)
- [Redis — FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/)
- [Redis — FCALL](https://redis.io/docs/latest/commands/fcall/)
- [Redis — FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/)
- [Redis — FUNCTION LIST](https://redis.io/docs/latest/commands/function-list/)
- [Redis — FUNCTION STATS](https://redis.io/docs/latest/commands/function-stats/)
- [Redis — FUNCTION DELETE](https://redis.io/docs/latest/commands/function-delete/)
- [Redis — FUNCTION FLUSH](https://redis.io/docs/latest/commands/function-flush/)
- [Redis — FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/)
- [Redis — FUNCTION DUMP](https://redis.io/docs/latest/commands/function-dump/)
- [Redis — FUNCTION RESTORE and policies](https://redis.io/docs/latest/commands/function-restore/)
- [Redis — Lua API and redis.register_function](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Jedis — FunctionCommands Java API](https://javadoc.io/static/redis.clients/jedis/5.0.1/redis/clients/jedis/commands/FunctionCommands.html)
