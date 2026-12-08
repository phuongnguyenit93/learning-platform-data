# Loading, Calling, and Managing Libraries with Redis Functions

## 1. Why Use Redis Functions Instead of Combining Commands from Java?

Redis supports many atomic operations such as `INCR`, `HINCRBY`, `SET ... NX`, and `ZINCRBY`. However, a multi-step business workflow can suffer from race conditions if the application reads and makes decisions client-side:

```text
Java A                           Redis                       Java B
  | GET stock:42 -> "1"            |                           |
  |                                |            GET -> "1" <----|
  | Condition in stock: true       |                           |
  |                                |       Condition: true     |
  | SET stock:42 0 --------------->|                           |
  |                                |<------------- SET ... 0   |
  | Both A and B report success    |                           |
```

Each individual `GET` or `SET` is atomic, but **the overall check-then-write step** is not atomic. One solution is moving short, well-scoped logic operating on Redis keys to the server side. Redis Functions allow **registering functions inside a library**, loading that library onto Redis, calling functions by name with `FCALL` or `FCALL_RO`, and managing code lifecycle.

Introduced in **Redis 7.0**, Redis Functions differ from keeping arbitrary Lua snippets in Java: code is **registered under function names**, organized into libraries, and becomes part of Redis state managed via `FUNCTION *` commands. Functions still require proper design for performance, atomicity, access control, and version compatibility.

**After this lesson, learners can:**

1. Write a `#!lua name=...` library and register multiple functions via `redis.register_function`.
2. Load a library with `FUNCTION LOAD` and invoke functions with `FCALL`/`FCALL_RO`.
3. Inspect and manage libraries using `FUNCTION LIST`, `FUNCTION STATS`, `FUNCTION DELETE`, `FUNCTION DUMP`, and `FUNCTION RESTORE`.
4. Understand `KEYS`, `ARGV`, `numkeys`, the `no-writes` flag, Redis Cluster, and ACLs.
5. Execute safe library versioning, replacement, backup, testing, and rollback.
6. Integrate a Java client without conflicting with live data mutations.

## 2. Three Layers to Distinguish: Library, Function, and Call

```text
Lua source file (library source)
  #!lua name=inventory_v1
  redis.register_function('reserve_stock_v1', callback)
  redis.register_function({function_name='read_stock_v1', ...})
           |
           | FUNCTION LOAD <library-source>
           v
Redis Function library: inventory_v1
           |
           +-- Function: reserve_stock_v1
           |      Call: FCALL reserve_stock_v1 1 stock:key 2
           |
           +-- Function: read_stock_v1 [no-writes]
                  Call: FCALL_RO read_stock_v1 1 stock:key
```

| Concept | Role | Example |
| --- | --- | --- |
| **Engine** | Runtime executing library code. Redis 7+ supports the Lua engine for Functions. | `lua` |
| **Library** | Unit containing source code and registered functions. | `inventory_v1` |
| **Function** | Global callback name callable by clients. | `reserve_stock_v1` |
| **KEYS** | List of keys declared by the caller for the invocation. | `stock:42` |
| **ARGV** | Non-key parameter values. | `2` (quantity) |
| **FCALL** | Calls a Function that may perform writes. | `FCALL reserve_stock_v1 1 stock:42 2` |
| **FCALL_RO** | Calls a Function declared read-only, under command constraints. | `FCALL_RO read_stock_v1 1 stock:42` |

Registered **function** names are not scoped solely to their library: avoid name collisions with functions from other libraries. Across multiple teams or deployments, choose specific names like `inventory_reserve_v1` or `orders_get_status_v2` to prevent clashes and stay recognizable.

**The load/management unit is the library; the invocation unit is the function.** `FCALL` takes a function name, **not** a dotted `library.function` pair as in many object-oriented languages.

## 3. Prerequisites: Version and Permissions

Not every Redis server supports Redis Functions. Check beforehand in your test environment:

```redis
INFO server
COMMAND INFO FUNCTION FCALL FCALL_RO
COMMAND INFO FUNCTION LOAD
```

If the server reports unknown commands, verify the version/distribution and endpoint permissions. Redis Functions were introduced in Redis 7; older versions support only `EVAL`/`EVALSHA` Lua scripting. Do not take a working Java client connection or `EVAL` success as proof that Functions are available.

Library administration commands may require distinct ACL permissions and must not be granted to ordinary web-request accounts. Separate identities:

- **Deployment/provisioning identity:** permitted to load, list, and replace libraries under an approved pipeline.
- **Application identity:** only needs permission to call allowed functions and access authorized keys.
- **Operations identity:** used for observability, backups, and controlled recovery actions.

Exact ACL behavior and capabilities must be tested on the real deployment. **Running a function server-side does not allow its logic to bypass tenant authorization or application key restrictions.** Validate authorization before building keys and calling functions.

## 4. Writing Your First Lua Library

Define the contents of library `inventory_v1.lua` as follows (this is an **in-lesson code sample**; you do not need to create external files to understand it):

```lua
#!lua name=inventory_v1

-- Callback for reading stock.
-- keys[1] = key holding quantity
redis.register_function{
    function_name = 'inventory_read_v1',
    callback = function(keys, args)
        local value = redis.call('GET', keys[1])
        return value or '0'
    end,
    flags = { 'no-writes' },
    description = 'Read a stock counter without modifying Redis'
}

-- Callback for reserving stock via check-and-decrement.
-- keys[1] = key holding quantity
-- args[1] = quantity to reserve (positive integer)
redis.register_function('inventory_reserve_v1', function(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply('ERR expected one key and one amount')
    end

    local amount = tonumber(args[1])
    if not amount or amount <= 0 or amount % 1 ~= 0 then
        return redis.error_reply('ERR amount must be a positive integer')
    end

    local currentText = redis.call('GET', keys[1])
    local current = tonumber(currentText or '0')
    if not current or current < 0 or current % 1 ~= 0 then
        return redis.error_reply('ERR stock is not a non-negative integer')
    end

    if current < amount then
        return 0  -- Insufficient stock; perform no update.
    end

    return redis.call('DECRBY', keys[1], amount)
end)
```

**Meaning of the example:**

- The first line must be the **engine shebang** with the library name: `#!lua name=inventory_v1`. This is metadata for `FUNCTION LOAD` to recognize engine and library, not an ordinary Lua comment.
- `redis.register_function` registers callbacks under names callable from clients.
- `keys[1]` in Lua is the first key declared by the caller. Lua uses **1-based** array indexing, while `FCALL` syntax counts keys via `numkeys`.
- `args[1]` is the quantity parameter, passed by Redis as a string; validate and convert it.
- `redis.call` invokes Redis commands from inside the function. Errors from `redis.call` propagate out; earlier Redis commands inside the same function are not automatically rolled back.
- `inventory_read_v1` is flagged `no-writes`, whereas `inventory_reserve_v1` can write.
- `DECRBY` runs **only after** checking sufficient stock, so two competing requests cannot decrement from the same stale value as with Java-side `GET`/`SET`.

This example illustrates an inventory counter on **one Redis key**. It does **not** form a transaction with SQL, emit order events, guarantee exactly-once ordering, or prevent duplicate retries of the same request. Function names carry a `v1` suffix to demonstrate versioning, not as a Redis syntax requirement.

## 5. FUNCTION LOAD: Loading Code as a Library

Syntax:

```redis
FUNCTION LOAD [REPLACE] function-code
```

`function-code` is **the entire library source**, including `#!lua name=...`, callbacks, and registrations. Redis parses, compiles, and loads the library; on success, it typically returns the library name.

In a POSIX shell with the source file present:

```bash
redis-cli -x FUNCTION LOAD < inventory_v1.lua
```

`redis-cli`'s `-x` flag reads standard input and passes it as the last argument of the command. This uses POSIX input redirection; on PowerShell or Java, pass **the full UTF-8 content** via your client API or CLI capabilities. Never pass the path `inventory_v1.lua` as the `FUNCTION LOAD` argument, because Redis **does not read files on the client machine**.

If you prefer not to create a physical file, an application/deployment tool can pass a single UTF-8 String containing the whole source:

```text
FUNCTION LOAD "<source with first line #!lua name=inventory_v1>"
```

That line is a protocol description; placeholders cannot run literally. In `redis-cli`, quote and newline escaping differences across OSes can mangle code. Passing the full source via a client API or stdin is safer for multiline libraries.

### What Happens During Load?

1. Redis reads the code and the engine/library header line.
2. Source is compiled and callbacks are registered via `redis.register_function`.
3. Library and function names must not clash with existing state, unless controlled replacement is permitted.
4. Once loaded, callers can invoke `FCALL`/`FCALL_RO` by function name.

**Loading is not calling.** `FUNCTION LOAD` does not execute `inventory_reserve_v1` to deduct stock; callbacks run only when invoked. Still, library top-level code executes at load time, so deploy only **trusted, reviewed, tested code**.

## 6. FCALL: Passing KEYS and ARGV by Contract

Syntax:

```redis
FCALL function numkeys [key [key ...]] [arg [arg ...]]
```

`numkeys` determines how many immediately following arguments belong to the **key** list. Remaining arguments belong to **`ARGV`**, not keys.

Test-Redis example after the library has been loaded:

```redis
SET lab:inventory:42 8
FCALL inventory_reserve_v1 1 lab:inventory:42 3
GET lab:inventory:42
FCALL inventory_reserve_v1 1 lab:inventory:42 6
GET lab:inventory:42
```

Expected results:

| Command | Result | Explanation |
| --- | --- | --- |
| `SET ... 8` | `OK` | Start with 8 items. |
| `FCALL ... 3` | `5` | Enough stock; deduct 3 and return remaining. |
| `GET ...` | `"5"` | Value currently held in Redis. |
| `FCALL ... 6` | `0` | Insufficient stock; callback returns 0 without deducting. |
| `GET ...` | `"5"` | Unchanged after rejection. |

### Declare Keys Explicitly; Never Hide Keys in ARGV

```redis
FCALL inventory_reserve_v1 1 lab:inventory:42 3
```

`keys[1]` receives `lab:inventory:42`; `args[1]` receives `3`.

Do not design a function that takes a key name in `args[1]` and runs `redis.call('GET', args[1])` to skip declaring `numkeys`. Redis needs **explicitly declared** key lists to validate routing, ACLs, and Redis Cluster constraints. Multi-key functions must also respect same-hash-slot requirements when applicable.

### Input Data Must Be Validated

Client arguments can include:

```text
"-1"     -> negative deduction; if unblocked, could increase stock
"0"      -> meaningless reservation
"abc"    -> not numeric
"3.5"    -> non-integer value
"999999999999999999999" -> risks exceeding numeric range
```

Before production use, add **upper-bound** checks, safe numeric ranges, overflow guards, and integer format validation. Lua numbers have representation limits; `tonumber` alone is not enough to validate huge IDs or integer values. For financial values or huge quotas, avoid Lua floating-point math when exact integer precision is mandatory.

## 7. FCALL_RO and the `no-writes` Flag

For read-only logic, Redis Functions let you register a function with a flag:

```lua
redis.register_function{
    function_name = 'inventory_read_v1',
    callback = function(keys, args)
        return redis.call('GET', keys[1]) or '0'
    end,
    flags = { 'no-writes' }
}
```

Once the library containing it is loaded:

```redis
FCALL_RO inventory_read_v1 1 lab:inventory:42
```

`FCALL_RO` may only be used with functions **declared non-writing** under Redis's execution rules; it is not an alias for `FCALL` on arbitrary functions. The `no-writes` flag lets Redis block disallowed writes and supports read queries on replicas/read-only connections where appropriate.

**Do not:**

- Call `inventory_reserve_v1` via `FCALL_RO`: that function executes `DECRBY`.
- Declare `no-writes` while attempting `redis.call('SET', ...)` expecting the write to succeed.
- Treat a non-writing function as "free": it still consumes Redis CPU and can read large datasets, raising latency.

A read function can be called via `FCALL` on a primary when permitted, yet when you want read-only enforcement and replica compatibility, use `FCALL_RO` per contract.

## 8. FUNCTION LIST: Inspecting Loaded Libraries and Code

Common syntax:

```redis
FUNCTION LIST
FUNCTION LIST WITHCODE
FUNCTION LIST LIBRARYNAME inventory_v1
FUNCTION LIST LIBRARYNAME inventory_v1 WITHCODE
```

`FUNCTION LIST` returns metadata about loaded libraries and functions; `WITHCODE` requests the library source code as well. Exact reply details may vary by Redis version; parse according to your client API and target version.

**Why use this command?**

1. Confirm a deployment actually contains the expected library.
2. Identify callable function names; prevent "function not found" errors.
3. Verify source/version after rollout.
4. Detect unused libraries or functions.

### Do Not Treat Library Name Alone as a Trusted Inventory

`inventory_v1` is just a name. Someone could load **different** code under the same name using `REPLACE`. For rigorous version management, track source, commit hashes, release IDs, or checksums in your deployment pipeline; compare source fetched via `FUNCTION LIST WITHCODE` against the approved artifact.

Never embed passwords, access tokens, or secrets inside Lua source: `WITHCODE`, backups, and logging can expose them. Manage sensitive config through proper secret mechanisms, never hardcoded into functions.

## 9. FUNCTION STATS: Inspecting Engine and Running Functions

```redis
FUNCTION STATS
```

This command observes Functions subsystem status—such as active engines, library/function counts, and any currently running function—structured per Redis's reply format. Do not assume every deployment prints an identical JSON object; `redis-cli` and Java clients may display replies differently.

For latency-sensitive apps, pair Function stats with:

```redis
INFO commandstats
INFO memory
SLOWLOG GET 10
```

`SLOWLOG` helps spot slow functions or commands, but it does not replace end-to-end Java tracing, `FCALL` call rates, p95/p99 latency, and error/timeout frequencies. Restrict monitoring command permissions appropriately.

**Core point:** a function with a large loop, multi-key scan, or heavy data work can block Redis while running. Never use Redis Functions for heavy CPU batch jobs or arbitrary network calls.

## 10. FUNCTION LOAD REPLACE: Library Replacement and Compatibility Risks

When a library already exists, `FUNCTION LOAD` with the same name fails. Redis provides:

```redis
FUNCTION LOAD REPLACE function-code
```

`REPLACE` overwrites the library sharing that name per Redis semantics. This is convenient for updates, but **does not automatically ensure backward compatibility** for Java instances still calling old functions.

### What Can Go Wrong During a Hot Replace

```text
Java instance v1     FCALL inventory_reserve_v1
                         |
                         v
Redis library inventory_v1 is REPLACED
                         |
                         +-- old callback semantics changed
                         +-- old callback removed
                         +-- new callback expects extra ARGV

Java v1 still running -> errors or misinterprets reply
```

Changing from "return remaining stock" to "return status code 0/1/2" under the same name `inventory_reserve_v1` can break old clients silently or violently, even when Redis loaded the code cleanly.

### Safer Strategy

- **Preserve the contract** of functions still used by active older clients.
- For breaking changes, create a **new library/function**, e.g., `inventory_v2`, `inventory_reserve_v2`.
- Keep function names **globally unique** across libraries.
- Deploy the new library first, check `FUNCTION LIST` and smoke tests, then shift Java traffic gradually.
- Keep v1 during the rollback window; run `FUNCTION DELETE inventory_v1` only when zero consumers remain.

Do not default to `REPLACE` for every release. If a library holds multiple functions, replacing the library affects **all functions in that library**, not just a single callback.

## 11. FUNCTION DELETE and FUNCTION FLUSH: Operation Scope Limits

To remove **one library**:

```redis
FUNCTION DELETE inventory_v1
```

This deletes the library and all functions registered by it. Afterward, any caller invoking `inventory_reserve_v1` or `inventory_read_v1` gets a function-not-found error.

To delete **all Function libraries**:

```redis
FUNCTION FLUSH
```

`FUNCTION FLUSH` is a destructive operation scoped to **all Functions loaded on the Redis server**, not "clear one function's cache." Some versions support `ASYNC`/`SYNC` options. Never run it on a shared production Redis just to update one library or troubleshoot routine bugs.

**Pre-deletion checklist:**

1. Inventory all clients, workers, and scheduled jobs referencing the function.
2. Confirm the new version's rollout and rollback readiness.
3. Have source backups and a restoration plan.
4. Ensure no active or scheduled calls still target the old function name.
5. Run `FUNCTION DELETE` only on the specific authorized library.

In labs, name your library `lab_...` on a test Redis; never delete libraries belonging to other apps or workers.

## 12. FUNCTION DUMP and FUNCTION RESTORE: Backing Up and Migrating Libraries

Redis provides export/import commands for Functions state:

```redis
FUNCTION DUMP
FUNCTION RESTORE serialized-value [FLUSH | APPEND | REPLACE]
```

`FUNCTION DUMP` returns a **binary payload** describing all loaded Function libraries—not plain Lua text and not a single function. Use a **binary-safe** client to save the payload rather than copying/pasting re-encoded text.

`FUNCTION RESTORE` ingests that blob with policies for handling existing libraries:

| Restore mode | Operational meaning |
| --- | --- |
| `APPEND` | Adds libraries from payload; name collisions with existing libraries cause restore to fail. |
| `REPLACE` | Replaces colliding library names per command semantics. |
| `FLUSH` | Clears all existing libraries before restoring from payload. **Very risky on shared servers.** |

Verify options/defaults and payload compatibility against your Redis version. Use `FLUSH` only when intentionally restoring the full Functions state and accepting deletion of libraries outside the payload.

### DUMP Is Not a Complete Application Backup

- It does not replace RDB/AOF backups of **Redis data**.
- If a function references keys like `stock:42`, library backups **do not contain** stock values.
- Backups are useful only alongside versioned library source, release metadata, checksums, and a tested restore procedure.
- Restoring across differing engines, versions, or permissions can fail; test restoration in a compatible staging environment first.

**Never** treat `FUNCTION DUMP` output as a UTF-8 string fed to a JSON serializer without binary encoding (e.g., Base64 if storing in JSON is truly needed). Use a binary-safe connection returning `byte[]`, write a binary file, verify its checksum, and test restoring on a test instance.

## 13. Functions vs. EVAL and EVALSHA

Redis supported Lua scripts via `EVAL`/`EVALSHA` before Redis Functions. Both run server-side logic, but differ in lifecycle:

| Criterion | EVAL / EVALSHA | Redis Functions |
| --- | --- | --- |
| Deployment unit | Lua script sent or referenced by SHA. | Named **library** with registered callbacks. |
| Invocation | `EVAL script numkeys ...` or `EVALSHA sha ...`. | `FCALL function numkeys ...`; reads use `FCALL_RO`. |
| Versioning | App manages body/hash and script cache. | Named library/function; load/replace/delete/dump. |
| Persistence across restart | Script cache must not be treated as durable code storage; clients may need to reload. | Function libraries are part of Redis state, persisted/replicated per configuration. |
| Multiple functions sharing helpers | Often requires bundling scripts or separate cache handling. | One library registers multiple functions and shares local helpers. |
| Compatibility | Useful on older Redis lacking Functions. | Requires Redis 7+ with Functions. |
| CPU/blocking cost | Blocks Redis if script is heavy. | Also blocks Redis if function is heavy. |

**Do not conclude Functions are always faster than EVAL** in benchmarks. Both run the same server-side Lua engine; Functions' standout benefit is **code/lifecycle management**. Pick based on server support, deployment workflow, and operational rules, then measure real latency.

## 14. Atomicity Does Not Equal Rollback

A function runs as a Redis execution unit without commands from other clients interleaving between its internal commands under normal execution. This is a major advantage for check-then-write logic.

However, **Redis Functions provide no automatic rollback** if a callback executes writes and then hits a runtime error.

Function **to avoid**:

```lua
redis.register_function('bad_transfer_v1', function(keys, args)
    redis.call('DECRBY', keys[1], 10)  -- Data already mutated.
    redis.call('LPUSH', keys[2], 'event')  -- May fail with WRONGTYPE.
    return 1
end)
```

If `LPUSH` errors because the second key is a String, the earlier `DECRBY` **is not undone**. Redis scripts/functions are atomic in **execution ordering and non-interleaving**, not SQL-style ACID transactions with per-change rollback.

Proper design:

1. Check argument counts and data types **before writing**.
2. Verify permissions, business rules, and required key existence.
3. Order writes to minimize error exposure.
4. If an invariant demands rollback across data stores, use a proper transaction/source-of-truth/outbox design.
5. Never use `redis.pcall` to hide all errors and report success; it only enables controlled error handling, not undoing prior commands.

When a function touches multiple keys, account for Redis Cluster, keys expiring between requests, and client timeouts.

## 15. Runtime Limits, FUNCTION KILL, and Timeout Handling

Long-running functions slow Redis down or temporarily block other commands. Lua execution thresholds and busy/timeout handling depend on Redis version and deployment config.

```redis
FUNCTION STATS
FUNCTION KILL
```

`FUNCTION KILL` is designed to halt a running function under **safe conditions**: if the function has already executed write commands, Redis generally **refuses to stop it** to avoid leaving partial writes. Therefore, never treat `FUNCTION KILL` as a "rollback switch."

### Three Types of Timeouts to Distinguish

| Timeout | Effect | What must NOT be inferred |
| --- | --- | --- |
| **Java command timeout** | Client stops waiting for reply. | Does not prove Redis failed to execute `FCALL`. |
| **Server script/function time limit** | Detects long execution/`BUSY` per config. | Not equivalent to rolling back executed commands. |
| **Business deadline** | Caps whole workflow including retries, network, and other steps. | Must not pile up unbounded retries while the server function runs. |

For instance, if `FCALL inventory_reserve_v1 ... 3` already decremented stock yet Java dropped connection before receiving the reply, resending the exact `FCALL` **will deduct stock a second time**. An atomic function **is not automatically idempotent**. Critical flows need an `operationId`, atomic receipt/dedup tracking, or an authoritative store with unique constraints and reconciliation.

Never put infinite loops, full keyspace scans, giant payload parsing, or AI model inference inside a Redis Function. Prefer **short functions with bounded work** and validated input sizes.

## 16. Redis Cluster and Key Declaration Rules

Redis Cluster routes commands by **key hash slot**. For multi-key `FCALL`, keys must obey the deployment's slot rules; in standard Redis Cluster, all keys touched in a single multi-key function must reside in **the same hash slot**, unless a supported capability/flag explicitly defines otherwise.

Example:

```text
inventory:{sku42}:stock
inventory:{sku42}:receipt:req-abc
```

Both keys share hash tag `{sku42}`, placing them in the same slot. A function updating stock and receipt can take:

```redis
FCALL inventory_reserve_with_receipt_v2 2 inventory:{sku42}:stock inventory:{sku42}:receipt:req-abc 3
```

**Note:** `inventory_reserve_with_receipt_v2` here is purely a **hypothetical design name**, not registered in Section 4's `inventory_v1` library; this command illustrates key structure and `numkeys=2`, and cannot run without deploying the corresponding v2 function.

Do not synthesize new keys by concatenating unchecked tenant/user IDs in Lua while declaring only one key in `FCALL`. Key lists must be supplied explicitly by the caller; apps must normalize namespaces and validate tenant permissions.

**Hash tag trade-off:** putting all items into `{all}` routes every key to one slot, creating a hot shard. Scope tags to the business entity that genuinely requires atomic updates, not "for convenience" at the expense of load distribution.

Do not treat Functions' replication/cluster capabilities as proof that every function automatically works on every node. Use cluster-aware clients and verify slots, ACLs, primary/replica roles, and function library state across nodes after deploys and failovers.

## 17. Java: Calling FCALL with Jedis by Contract

Example using a Jedis version with the `fcall` API. **Assumes `inventory_v1` was already loaded during deployment**; applications should not run `FUNCTION LOAD` on every request.

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisFunctionsInventoryExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String key = "lab:inventory:java-demo";
            jedis.set(key, "8"); // Set up test data.

            Object stockBefore = jedis.fcall(
                    "inventory_read_v1",
                    List.of(key),
                    List.of()
            );

            Object afterReserve = jedis.fcall(
                    "inventory_reserve_v1",
                    List.of(key),
                    List.of("3")
            );

            Object stockAfter = jedis.fcall(
                    "inventory_read_v1",
                    List.of(key),
                    List.of()
            );

            System.out.println("before=" + stockBefore);
            System.out.println("result=" + afterReserve);
            System.out.println("after=" + stockAfter);
        }
    }
}
```

**Explanation:**

- `List.of(key)` sets `numkeys = 1`; the args list passes the quantity or is empty.
- `inventory_read_v1` is declared `no-writes`, though the example calls `fcall` for broad API familiarity; when your client supports `FCALL_RO`, prefer the read-only variant for read queries.
- `inventory_reserve_v1` returns the remaining stock or `0` on insufficient inventory per the example contract. Java must inspect the actual client reply type rather than guessing JSON strings.
- If the library has not been loaded yet, `fcall` throws an error; the client **does not** load code from the classpath automatically.

Jedis APIs, method signatures, and read-only support can differ across versions; verify against your project's pinned dependency. The same applies to Lettuce: pick Functions APIs matching your version rather than assuming `functionLoad` or `fcallReadonly` shares identical signatures across releases.

### Production Application Practices

- Reuse configured clients/pools rather than opening new connections per HTTP request.
- Grant apps permission for `FCALL` and required keys only; isolate `FUNCTION LOAD/DELETE` deploy privileges.
- Enforce command timeouts, overall deadlines, and conditional retries. **Never blindly retry** write commands with unknown outcomes.
- Emit metrics by `functionName`, `libraryVersion`, duration, and error class; avoid logging sensitive payloads/IDs.
- During rollouts, ensure the function/library is loaded **before** Java starts calling the new version, with a rollback path ready.

## 18. Release, Verification, and Library Rollback Process

A standard process includes the following steps.

### Step 1 — Define the Contract

Document for every function:

| Attribute | Example `inventory_reserve_v1` |
| --- | --- |
| Function name | `inventory_reserve_v1` |
| Library name | `inventory_v1` |
| Key count | 1 |
| Meaning of `KEYS` | `KEYS[1]`: stock for one SKU |
| Meaning of `ARGV` | `ARGV[1]`: positive integer to reserve |
| Result | Remaining stock; `0` if insufficient |
| Error conditions | Bad arguments, wrong key type, invalid stock value |
| Read/write | Writes if stock is sufficient |
| Idempotency | Not included; avoid blind retries after timeout |
| Minimum Redis | Redis 7+ with Functions |

### Step 2 — Pre-Deployment Testing

- Parse/validate source and run smoke tests on a compatible test Redis.
- Test missing/extra args, 0/negative/invalid numbers, missing keys, and `WRONGTYPE`.
- Test concurrent calls to confirm invariants hold under contention.
- Verify no writes occur before avoidable validation errors; check execution bounds and duration.
- Verify the app account has `FCALL` permission and **lacks** library admin rights when unnecessary.

### Step 3 — Load and Verify

```redis
FUNCTION LIST LIBRARYNAME inventory_v2
```

If v2 is not loaded yet, load the reviewed v2 source with `FUNCTION LOAD`, then run:

```redis
FUNCTION LIST LIBRARYNAME inventory_v2 WITHCODE
FUNCTION STATS
```

Do not automatically run `FUNCTION LOAD REPLACE` if v2 already exists without checking the release ID. For libraries requiring fast rollback, keep v1 loaded and callable.

### Step 4 — Shift Traffic by Version

```text
Deploy library inventory_v2
         |
         v
Smoke test FCALL on test key
         |
         v
Java 1% -> 10% -> 50% -> 100% calling v2 function
         |
         v
Monitor errors, p95/p99, keys, retries, data invariants
         |
         +-- Threshold breached: halt rollout, revert to v1
         |
         +-- Stable: hold during rollback window, then delete v1 carefully
```

Do not consider a single `FUNCTION LOAD` success enough: the new function might run cleanly yet **return data incompatible with Java's contract**. Check replies, resulting key state, TTLs, and business branch logic.

### Step 5 — Rollback and Cleanup

Rollback is safe only when data written by v2 remains compatible with v1 functions and clients. If v2 altered schemas or created new keys, rollback may need reverse migration, dual-reads, or a dedicated state-transition plan.

Once you are sure all old clients are gone:

```redis
FUNCTION DELETE inventory_v1
```

Do not remove a library solely because "no calls were seen for a few minutes": background jobs, schedulers, or apps in other regions may still use it. Check metrics, dependency inventories, and rollback retention windows.

## 19. Common Errors and Diagnostics

| Symptom | Common cause | Troubleshooting |
| --- | --- | --- |
| `unknown command FUNCTION` | Server too old or Functions disabled. | Check `INFO server` and capabilities. |
| `FUNCTION LOAD` fails on valid plain Lua. | Missing `#!lua name=...` shebang or invalid `redis.register_function`. | Inspect header and registrations. |
| Load reports library already exists. | Same library name already loaded. | Use new versioned library or authorized `REPLACE`; do not delete recklessly. |
| Load reports duplicate function name. | Function names are globally scoped. | Use unique names per product/version. |
| `FCALL` reports function not found. | Library not loaded on current deployment or deleted/replaced. | Check `FUNCTION LIST`, rollout, and target endpoint. |
| Function receives wrong keys/args. | Wrong `numkeys` count. | Check `KEYS`/`ARGV` contract and arg counts. |
| `FCALL_RO` rejects function. | Function writes or lacks `no-writes`. | Classify callbacks accurately; never bypass read-only checks. |
| `FCALL` fails with `CROSSSLOT`. | Keys in one function sit in different slots. | Design intentional hash tags. |
| Function errors after decrementing stock. | Earlier write succeeded; runtime errors do not roll back. | Validate before writing; inspect and reconcile data. |
| Java times out yet stock changed. | Command ran, reply lost/delayed. | Never retry blindly; use idempotency and state reconciliation. |
| `FUNCTION LIST WITHCODE` shows unexpected code. | `REPLACE` or manual deploy altered library. | Compare source checksum against approved release. |
| `FUNCTION DUMP` corrupted when saved as text. | Payload is binary. | Use binary-safe clients/files and checksums. |
| `FUNCTION RESTORE FLUSH` wiped other libraries. | `FLUSH` removes all existing libraries. | Never run in shared production without a full restore plan. |
| `FUNCTION DELETE` broke apps after deploy. | Old clients still called deleted library's function. | Follow expand–migrate–contract for libraries and callers. |
| Long function causes Redis `BUSY`. | Unbounded logic, heavy loops/CPU work. | Bound work, check `FUNCTION STATS`, set latency alerts. |
| Replica refuses `FCALL_RO`. | Missing library/config/ACL/routing setup. | Check replication, role, flags, and read-only settings. |

## 20. Hands-On Practice on Test Redis

Never run `FUNCTION FLUSH` on a shared server. Give your library a distinct name `lab_inventory_v1` if other apps' libraries exist; when renaming the library in code, keep function names unique and descriptive.

### Exercise A — Load and Call a Library

1. Write the library from Section 4, renaming the library to `lab_inventory_v1` and functions to `lab_inventory_read_v1` and `lab_inventory_reserve_v1` to avoid collisions.
2. Load the source using `FUNCTION LOAD` on a test Redis.
3. Run `FUNCTION LIST LIBRARYNAME lab_inventory_v1 WITHCODE` to verify.
4. Run `SET lab:stock:42 10`; call `FCALL lab_inventory_reserve_v1 1 lab:stock:42 4`.
5. Check `GET lab:stock:42`; expect `6`.
6. Try reserving 8 when 6 remain; expect rejection and stock **unchanged**.

### Exercise B — Testing Keys/Args and `no-writes`

With the sample library loaded, run:

```redis
FCALL_RO lab_inventory_read_v1 1 lab:stock:42
FCALL lab_inventory_reserve_v1 1 lab:stock:42 -1
FCALL lab_inventory_reserve_v1 0 lab:stock:42 1
```

Explain why the first belongs to read-only calls; the second is rejected for negative amount; and the third **declares zero keys**, causing the callback to return an error when inspecting `KEYS`. Key names must never move into `ARGV` to dodge routing constraints.

### Exercise C — Deploying a New Library Version

Create library `lab_inventory_v2` with a distinct function name `lab_inventory_reserve_v2`, adding an `operationId` parameter to the new contract. Write contract tables for v1/v2; plan loading v2 first, migrating callers, monitoring errors, and rolling back. Never claim v2 achieves exactly-once solely because it accepts `operationId`: you must verify receipt/dedup storage coordinates safely with stock deduction.

### Exercise D — DUMP/RESTORE in an Isolated Environment

1. Call `FUNCTION DUMP` with a binary-safe client; save the blob and its checksum.
2. On **another test Redis with no data to preserve**, restore the payload under an allowed mode.
3. Verify with `FUNCTION LIST` and smoke-test `FCALL`.
4. Explain why restoring function source does not restore `lab:stock:42` unless key data was backed up separately.
5. Distinguish `APPEND`, `REPLACE`, and `FLUSH`; identify which mode can wipe other libraries.

### Exercise E — Runtime Errors, Timeouts, and Redis Cluster

Given a hypothetical function calling `DECRBY` on a stock key then `LPUSH` on a String key:

1. Why does the second command fail without rolling back the earlier stock change?
2. If Java times out during `FCALL`, is it safe to resend the call?
3. What hash tag should be used for the stock key and receipt key of the same SKU?
4. Why should all SKUs not share a single `{all}` hash tag?
5. List ways to monitor `FCALL` latency, `BUSY`, error rates, and version mismatches.

### Self-Assessment Questions

1. Which Redis version introduced Redis Functions?
2. How do a library and a function differ in lifecycle, naming, and invocation?
3. What does the line `#!lua name=inventory_v1` do?
4. Why must `redis.register_function` execute when loading a library?
5. How does `FCALL func 2 keyA keyB arg1` map `KEYS` and `ARGV`?
6. Why should keys never be hidden in `ARGV`?
7. How are the `no-writes` flag and `FCALL_RO` related?
8. What does `FUNCTION LIST WITHCODE` inspect, and what risk arises if secrets are embedded in code?
9. When is `FUNCTION LOAD REPLACE` used, and why is changing an old callback's contract dangerous?
10. How do `FUNCTION DELETE` and `FUNCTION FLUSH` differ?
11. Is `FUNCTION DUMP`'s payload a plain Lua text file? Does it contain application key data?
12. Why do Redis Functions typically deploy more reliably than relying solely on `EVALSHA`'s script cache?
13. If a Function hits a runtime error after a write, does it roll back that write?
14. Why doesn't a Java command timeout prove `FCALL` failed to write?
15. Why do hash-slot constraints matter when `FCALL` uses multiple keys?
16. Why is idempotency still needed for write-performing functions?
17. When can a v1 library be deleted after v2 is deployed?

## 21. Summary

**Redis Functions** turn server-side logic from ad-hoc Lua script calls into **named libraries with registered functions and a managed lifecycle**. Write source starting with `#!lua name=...`, register callbacks via `redis.register_function`, load via `FUNCTION LOAD`, invoke via `FCALL` or `FCALL_RO`, and inspect via `FUNCTION LIST`/`FUNCTION STATS`. For backups or migration, use `FUNCTION DUMP`/`FUNCTION RESTORE`; for updates or removal, use versioned libraries, `REPLACE`, or `FUNCTION DELETE` under controlled procedures.

The standout advantages are preventing race conditions in check-then-write flows and **managing code under stable names**. Still, atomic execution **does not automatically provide rollback, idempotency, absolute durability, or cross-system SQL/Kafka transactions**. For Java applications on Redis Cluster, declare `KEYS` explicitly, keep related keys in compatible slots, enforce ACLs, keep functions short, test timeouts/unknown outcomes, and deploy libraries compatibly with active callers.

### References

- Redis Docs — [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
- Redis command reference — [FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/), [FUNCTION LIST](https://redis.io/docs/latest/commands/function-list/), [FUNCTION DELETE](https://redis.io/docs/latest/commands/function-delete/).
- Redis command reference — [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/), [FUNCTION STATS](https://redis.io/docs/latest/commands/function-stats/).
- Redis command reference — [FUNCTION DUMP](https://redis.io/docs/latest/commands/function-dump/), [FUNCTION RESTORE](https://redis.io/docs/latest/commands/function-restore/), [FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/).
