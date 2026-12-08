# Replication, Persistence, and Deployment of Scripts or Functions in Redis

## 1. Context: Atomic Logic Also Needs an Operational Lifecycle

Redis is commonly used in Java systems for caching, session management, counters, Sets, Sorted Sets, Streams, TTL, replication, and clustering. When an operation needs to **read – check – write multiple commands without other clients interleaving**, you can use Lua scripts via `EVAL`/`EVALSHA` or **Redis Functions** via `FCALL`.

Suppose a course-enrollment system has two keys:

~~~text
course:{redis101}:remaining   = "1"          # Redis String
course:{redis101}:enrolled    = Set user ID  # Redis Set
~~~

A short Lua snippet can check available seats and whether the user is already enrolled, then decrement `remaining` and add the user to the Set in **one server-side execution**. That eliminates the race between two concurrent enrollment requests.

Yet in production operations, further questions arise:

- Which servers have the script loaded? After a restart or failover, will `EVALSHA` still work?
- If the primary runs a script producing two writes, **what does the replica receive**? How do those mutations enter AOF?
- How are Redis Functions stored and replicated differently from the script cache?
- How do you deploy new versions, run canaries, roll back, and ensure every primary in Redis Cluster holds the needed logic?
- Can a single successful `EXEC`/`EVAL` reply prove data is durable?
- When logic changes, how do you keep clients from calling the wrong version or re-applying requests after timeouts?

This lesson focuses on **replication, persistence, and deployment of scripts or functions**, not just writing Lua. It belongs to the **Lua and Functions** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, linking to persistence (RDB/AOF), replication, failover, Redis Cluster, Java clients, and performance diagnostics.

After this lesson, you will be able to:

1. Distinguish **script execution results**, **script code cache**, and **Redis Function libraries**.
2. Explain the differences between **replication of effects**, RDB/AOF, failover, and a client acknowledgment.
3. Use `SCRIPT LOAD`, `SCRIPT EXISTS`, `EVALSHA`, and handle `NOSCRIPT` properly.
4. Create, invoke, and inspect a Functions library using `FUNCTION LOAD`, `FCALL`, `FUNCTION LIST`, and `FUNCTION STATS`.
5. Understand how Functions integrate with persistence and replication, along with the limits of asynchronous replication.
6. Design versioned deployments, canaries, rollbacks, backups, restores, and multi-node rollouts.
7. Handle ACLs, timeouts, idempotency, long-running scripts, and Redis Cluster constraints.
8. Conduct controlled restart/failover tests and inspect real state rather than relying on assumptions.

## 2. Four Concepts That Must Stay Separate

| Concept | What it is | What it does NOT equal |
|---|---|---|
| **Lua source code** | Script text or function library managed by the engineering team | Data written inside Redis |
| **Script cache** | Lua code known to a server via `EVAL`/`SCRIPT LOAD`, indexed by SHA | Durable storage surviving restarts/failovers |
| **Function Libraries** | Functions registered via `FUNCTION LOAD` and managed by Redis as libraries | Ephemeral `EVAL` scripts on a client |
| **Write effects** | `SET`, `SADD`, `DECR`... mutations generated when a script/function runs | Copies of the source code itself or safe retryability |

For example, running:

~~~redis
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
~~~

asks the server to **execute logic** incrementing a counter. When the server returns a number, what is confirmed is that this execution ran and returned that value; it does not mean the script text was persisted into a durable artifact store across all nodes.

If replaced with Redis Function `FCALL inc_one_v1 1 app:lab:lua:counter`, the application calls a function **already deployed on the server**, rather than transmitting source code on every call. Still, operation atomicity and data durability remain **two separate concerns**.

### 2.1. Lifecycle Diagram

~~~mermaid
flowchart TB
    A["Lua source code in repository/release"] --> B{"Deployment method?"}
    B --> C["EVAL or SCRIPT LOAD"]
    B --> D["FUNCTION LOAD library"]
    C --> E["Script cache on Redis server"]
    D --> F["Function Libraries managed by Redis"]
    E --> G["EVALSHA execution"]
    F --> H["FCALL execution"]
    G --> I["Key/value mutations (write effects)"]
    H --> I
    I --> J["Replication to replicas"]
    I --> K["RDB/AOF persistence per config"]
    D --> L["Function definitions also participate in replication/persistence"]
~~~

The diagram highlights **two separate paths**: the deployed logic and the data mutations that logic creates. Having a Function persisted does not automatically make a business request execute exactly once.

## 3. Recap of Atomicity and Crucial Limitations

In Redis's standard execution model, a Lua script or Redis Function runs so that **commands from other clients do not interleave between steps** of the executing logic. That lets you read conditions and write atomically on the server, rather than doing `GET` then `DECR` across two Java round trips.

However:

- **No automatic rollback** for executed writes if a later command inside the script/function hits a runtime error.
- No transactions spanning Redis and external databases, email, or payment services.
- Long-running scripts/functions can **block other Redis requests**, hurting tail latency.
- A successful reply does not prove writes were fsynced to disk or received by every replica.
- If the client loses the reply after the server wrote data, retrying without idempotency repeats the effect.
- In Redis Cluster, keys touched together in one script/function typically must share **the same hash slot**.

### 3.1. Example of a Runtime Error Without Rollback

~~~lua
redis.call('SET', KEYS[1], 'written')
redis.call('INCR', KEYS[2]) -- key2 might hold "not-a-number"
return 'ok'
~~~

If `INCR` fails, the first key **has already been written**. Redis does not revert to the state before the script ran. Therefore, in production logic, check **TYPE, ranges, schemas, permissions, and preconditions before writing**, and have a reconciliation plan if unexpected post-write errors occur.

### 3.2. Atomic Execution Does Not Mean Distributed Transaction

A function touching two **same-slot** keys protects invariants across those two keys within one Redis node. However, if payment data resides in another database, or two keys live in different Redis Cluster slots, a function cannot merge them into a system-wide atomic transaction.

## 4. Script Cache: EVAL, SCRIPT LOAD, and EVALSHA

### 4.1. The EVAL Command

Basic syntax:

~~~redis
EVAL script numkeys key [key ...] arg [arg ...]
~~~

Example:

~~~redis
SET app:lab:lua:counter 0
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
GET app:lab:lua:counter
~~~

- `script` is the Lua source string.
- `numkeys` specifies how many of the following arguments are keys.
- Keys are accessed via `KEYS[1]`, `KEYS[2]`...
- Data parameters arrive via `ARGV[1]`, `ARGV[2]`...

Redis can cache script code by content digest for reuse. Still, **never treat the script cache as a durable artifact**.

### 4.2. SCRIPT LOAD

~~~redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
~~~

Returns a **SHA1 digest** of the script body. This identifier hashes **the exact bytes of the script**, not a business name chosen by your team. Changing a single character changes the digest.

After receiving the real digest from the server, you can call:

~~~text
EVALSHA <sha1-of-script> 1 app:lab:lua:counter
~~~

The line above is a **syntax template**; do not run `<sha1-of-script>` literally. In Java deployments, keep the script source in the application artifact and derive/track its SHA rather than hardcoding a guessed digest.

Command to inspect cache presence:

~~~text
SCRIPT EXISTS <sha1-of-script>
~~~

`SCRIPT EXISTS` only reflects the script cache of **the queried server**. It proves nothing about the rest of the cluster, replica nodes, or a newly promoted primary after failover.

### 4.3. Why Can EVALSHA Hit NOSCRIPT?

Common scenarios:

1. A Redis server **restart** clears the non-persistent script cache.
2. Someone ran `SCRIPT FLUSH` on the instance.
3. The client switched nodes after **failover** or resharding.
4. Redis Cluster routed the script to a node that had never seen the digest.
5. Newer Redis versions can **evict scripts loaded via `EVAL`** (e.g., since Redis 7.4), so never assume an infinite cache.

When `EVALSHA` returns `NOSCRIPT`, the usual recovery is **sending the source via `EVAL` or `SCRIPT LOAD`**, then calling with the matching digest. Still enforce idempotency if **business execution status** is uncertain after a network timeout; `NOSCRIPT` differs from "command ran but reply dropped."

### 4.4. SCRIPT FLUSH and the Script Cache

~~~redis
SCRIPT FLUSH
~~~

Clears the script cache on the target Redis server. Do not run casually in production: apps relying on `EVALSHA` without `NOSCRIPT` handling will fail en masse.

`SCRIPT FLUSH` **does not delete Redis data keys**, and **does not replace `FUNCTION FLUSH`**. Script cache and Redis Function libraries have independent lifecycles. Depending on distribution/version, `SCRIPT FLUSH` may support sync/async modes, so check syntax before running.

**Rule:** always keep **script sources** in the application release/deployment; digests are solely a call-optimization handle.

## 5. Redis Functions: Libraries as the Deployment Unit

Introduced in Redis 7, Redis Functions let you register server-side logic inside libraries. Unlike `EVAL`, loaded functions are invoked by **function name**:

~~~text
FCALL function_name numkeys key... arg...
~~~

Function names live in Redis's function registry; pick names/versions carefully to avoid collisions across libraries, never assuming two separate libraries can register the same function name simultaneously.

### 5.1. Lua Library Template

Counter library example:

~~~lua
#!lua name=lab_counter_v1

redis.register_function('lab_inc_one_v1', function(keys, args)
  if #keys ~= 1 then
    return redis.error_reply('one key required')
  end

  local currentType = redis.call('TYPE', keys[1]).ok
  if currentType ~= 'none' and currentType ~= 'string' then
    return redis.error_reply('wrong counter type')
  end

  return redis.call('INCR', keys[1])
end)
~~~

Components:

- `#!lua name=lab_counter_v1` declares the engine and **library** name.
- `redis.register_function` registers client-callable functions.
- `keys` is the key list passed per `numkeys`.
- `args` holds non-key arguments.
- `redis.call` invokes Redis commands server-side.
- The function returns the `INCR` result to the client.

This example expects **one counter key**; if that key holds a non-integer String, `INCR` will still error. Production code should validate state more strictly whenever wrong types/contents could appear.

### 5.2. FUNCTION LOAD, FCALL, FUNCTION LIST

Conceptual workflow once the Lua library is packaged in a managed release artifact:

~~~text
FUNCTION LOAD "<full-library-source>"
FCALL lab_inc_one_v1 1 app:lab:function:counter
FUNCTION LIST
FUNCTION STATS
~~~

`FUNCTION LOAD` takes **the library source code**, not a file path. In `redis-cli` or deployment tools, pass the intact Lua text per tool syntax; the lines above use placeholders and **cannot run verbatim**.

Once the library is loaded in a lab:

~~~redis
SET app:lab:function:counter 0
FCALL lab_inc_one_v1 1 app:lab:function:counter
FCALL lab_inc_one_v1 1 app:lab:function:counter
GET app:lab:function:counter
~~~

After two successful calls, the value is `2`.

Common management/observability commands:

| Command | Purpose |
|---|---|
| `FUNCTION LOAD` | Loads a named library; supports optional `REPLACE` |
| `FUNCTION LIST` | Lists libraries/functions on the node |
| `FUNCTION LIST WITHCODE` | Inspects library source if permitted |
| `FUNCTION STATS` | Server statistics on function execution |
| `FCALL` | Invokes a registered function; may write data |
| `FCALL_RO` | Invokes a function flagged read-only where supported |
| `FUNCTION DUMP` | Exports functions in binary form for controlled migration/backup |
| `FUNCTION RESTORE` | Restores a function archive with conflict-resolution policies |
| `FUNCTION DELETE` | Deletes one specific library |
| `FUNCTION FLUSH` | Deletes all libraries/functions on server: destructive op needing strict control |

### 5.3. FCALL_RO vs. FCALL

Read-only functions can be registered with the `no-writes` flag under the Redis Functions API, allowing invocation via `FCALL_RO` on supporting servers. This fits running read logic on replicas without issuing writes.

Still, reading from a replica can **lag behind the primary** due to asynchronous replication, so a successful read-only call does not guarantee the freshest state. Furthermore, read functions still consume CPU and block other work if slow.

### 5.4. EVAL_RO vs. EVAL

In supporting Redis versions (Redis 7+), `EVAL_RO` provides **read-only** script execution. It is not a way to bypass ACLs or sneak writes onto replicas. Write commands inside read-only scripts are blocked by Redis.

Applications should model the **read/write nature** of scripts and functions explicitly, as it governs replica routing, permissions, and consistency expectations.

## 6. Lifecycle Comparison: Script Cache vs. Function Libraries

| Property | EVAL/EVALSHA script | Redis Function |
|---|---|---|
| How code reaches server | `EVAL` or `SCRIPT LOAD` | `FUNCTION LOAD` |
| Optimized invocation | Digest via `EVALSHA` | Name via `FCALL` |
| Deployment unit | Source bundled with client/release | Library deployed to Redis |
| Business naming | Managed client-side | Function name / library name |
| Survival across restart | **Do not trust cache**; must be ready to reload | Libraries managed in Redis persistence |
| After failover | New node may lack cached script | Replicas receive replicated libraries; still verify sync/failover |
| Risk if cache/library wiped | `NOSCRIPT` on `EVALSHA` | `FCALL` reports missing function/library |
| Data mutation | Lua reads/writes via `KEYS`/`ARGV` | Callback reads/writes via `keys`/`args` |
| Atomic execution | Yes, within script scope | Yes, within function scope |
| Rollback on runtime error | **No** | **No** |
| Versioning | Source/digest and app release strategy | Library/function names, `FUNCTION LOAD REPLACE`, or side-by-side versions |
| Access control | `EVAL`/`SCRIPT` ACLs and key patterns | `FUNCTION`/`FCALL` ACLs and key patterns |
| Cross-failure exactly-once | Not built-in | Not built-in |

**Key takeaway:** Redis Functions make **managing server-side code deployment** cleaner, yet they do not turn updates into cross-database transactions or guarantee zero data loss across every failover.

## 7. Replication of Effects: What Does a Replica Receive When a Script Runs?

When a Lua script or Redis Function executes on the **primary** and mutates data, Redis must propagate those changes to replicas and persistence via replication/AOF.

In Redis 7+, script replication uses **replication of effects**: the actual write commands performed by the script are emitted for replication and AOF, rather than making replicas re-run the script from scratch with potentially non-deterministic inputs.

Example script:

~~~lua
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 'ok'
~~~

Conceptually, the primary emits **two data mutations**; replicas receive those effects to converge on the same state. Do not assume replicas invoke `EVALSHA` with the same digest or must hold the script source in cache to receive write effects.

### 7.1. Visualizing the Replication Flow

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant P as Redis primary
    participant R as Redis replica
    participant D as AOF/RDB (per config)
    C->>P: EVAL / FCALL
    Note over P: Runs logic and generates write effects
    P-->>C: Reply
    P->>R: Replicates mutations per Redis mechanism
    P->>D: Writes/queues to persistence per config
    Note over P,R: Reply timing does not imply synchronous durability
~~~

**This diagram shows conceptual relationships**, not a strict physical ordering where replies always precede replication/AOF buffering. Redis uses buffers, event loops, and configured persistence policies.

### 7.2. Version History and Caveats to Note

Older Redis versions supported different script replication modes, including verbatim **script replication**. On modern Redis, rely on **replication of effects** documented for your actual version; never copy legacy snippets altering Lua replication flags without checking compatibility.

Operations documentation should capture:

- Redis version and how scripting/Functions are provisioned.
- Propagation of **write effects** to replicas.
- How **`FUNCTION LOAD`/restore** propagates function definitions, distinct from `FCALL` write effects.
- RPO, AOF/RDB configuration, and failover behavior.
- Per-node script caches can differ; **cache synchronization** is not required for data consistency of replicated effects.

### 7.3. Asynchronous Replication Still Has a Data-Loss Window

Redis replication is typically **asynchronous**. If the primary replies success and crashes right before replicas receive a mutation, the newly promoted primary **may lack that update**.

This is a data consistency/durability issue that **is not solved merely by switching from `EVALSHA` to `FCALL`**. Similarly, loading a Function library on the primary does not mean every replica instantly holds that library before replication catches up.

For high durability requirements, design persistence, replication acknowledgments, backups, reconciliation, and failover around real SLAs.

## 8. Persistence via RDB, AOF, and How Functions Differ

### 8.1. What Do RDB and AOF Solve?

**RDB** writes point-in-time dataset snapshots per configured intervals. **AOF** logs write operations under configured append/rewrite and `fsync`/`fdatasync` policies. On recovery, Redis rebuilds state from available persistence files.

In a Redis running Lua/Functions:

- **Write effects** of scripts/functions modify the dataset, so they flow into RDB/AOF per Redis version and config.
- **The script cache** for `EVAL`/`SCRIPT LOAD` is an execution cache and must not be assumed persisted in RDB/AOF as a durable library. After restarts, applications must be prepared to reload.
- **Function libraries** are managed by Redis as persistent state integrated into persistence/replication once loaded, unlike ordinary script caches.

Configuring RDB/AOF still does not guarantee **every** acknowledged operation survives every crash. Evaluate snapshot frequency, AOF fsync policy, replication health, and crash windows.

### 8.2. Event Comparison Table

| Event | EVAL/EVALSHA script cache | Redis Function library | Data written by logic |
|---|---|---|---|
| Client disconnects, server stays up | Cache may remain, never guaranteed forever | Library remains managed on server | Data is not lost just from client disconnect |
| Redis process restarts | **Must expect cache miss/`NOSCRIPT`** | Restored via configured persistence | Depends on RDB/AOF and durability state |
| `SCRIPT FLUSH` | Clears script cache as commanded | Does not delete Functions | Dataset untouched |
| `FUNCTION FLUSH` | Does not clear EVAL cache | Deletes function libraries per command scope | Keys/values untouched |
| Primary failover | New primary may lack script digest | Library should be replicated to replica/new primary | Unreplicated writes may be lost |
| RDB/AOF restore | Clients must reload scripts if cache empty | Libraries restored from compatible snapshot/log | Data restored to persistence point |
| Script source changes | SHA usually changes | Requires library/function version or load/replace | Old data is not auto-migrated |
| Moving to another Cluster | Warm/load cache on target nodes | Deploy/restore libraries across nodes/process | Separate data migration needed |

**Important point:** libraries and datasets can be at different recovery points if manual backups, file copies, or deploys go out of sync. Never copy files blindly without understanding state and restoration order.

### 8.3. Crash-Window Example

Suppose:

~~~text
T0: Primary receives EVAL and updates inventory.
T1: Redis returns success to client.
T2: Primary crashes before writes satisfy SLA durability conditions.
T3: Redis boots from older snapshot or promotes a lagging replica.
~~~

After T3, inventory **may lack the T0 update**. Redis Functions do not alter this reality: Functions change how code is managed, not crash durability of writes.

For non-reconstructible data, pair Redis with an authoritative transactional database or durability architecture matching acceptable risk. For caches, rebuild from the database on loss.

### 8.4. FUNCTION DUMP and FUNCTION RESTORE

Redis provides:

~~~text
FUNCTION DUMP
FUNCTION RESTORE <binary-payload> [FLUSH|APPEND|REPLACE]
~~~

`FUNCTION DUMP` exports functions as a **binary payload**. It is neither human-readable JSON nor a general key/value backup. `FUNCTION RESTORE` provides conflict policies for pre-existing libraries depending on version.

Rules:

1. Never copy raw binary output through terminals or docs where bytes get corrupted.
2. Store archives in an access-controlled, encrypted artifact/backup store.
3. Verify compatibility with the target Redis version and restore syntax.
4. On instances already holding libraries, resolve conflicts intentionally with `FLUSH`/`APPEND`/`REPLACE`; **never** restore blindly into production.
5. Test restoring on staging/sandbox instances before official use.
6. Function library backups **never** replace dataset backups, schemas, or release history.

Never run `FUNCTION FLUSH` followed by `FUNCTION RESTORE` on live traffic just to test an archive.

## 9. From Lua Script to Redis Function: A Practical Example

Goal: enroll a user in a class without decrementing seats if already enrolled or if seats hit zero.

Data:

~~~text
KEYS[1] = course:{redis101}:remaining  (String integer, initialized)
KEYS[2] = course:{redis101}:enrolled   (Set of user IDs)
ARGV[1] = stableUserId
~~~

Both keys share hash tag `{redis101}`, placing them in the same Redis Cluster slot.

### 9.1. EVAL Lua Script Version

~~~lua
-- KEYS[1] remaining, KEYS[2] enrolled
-- ARGV[1] stableUserId
local remainingKey = KEYS[1]
local enrolledKey = KEYS[2]
local userId = ARGV[1]

if redis.call('TYPE', remainingKey).ok ~= 'string' then
  return redis.error_reply('MISSING_OR_INVALID_REMAINING')
end

local memberType = redis.call('TYPE', enrolledKey).ok
if memberType ~= 'set' and memberType ~= 'none' then
  return redis.error_reply('INVALID_ENROLLED_TYPE')
end

local raw = redis.call('GET', remainingKey)
local n = tonumber(raw)
if not n or n < 0 or n % 1 ~= 0 then
  return redis.error_reply('INVALID_REMAINING_VALUE')
end

if not userId or userId == '' then
  return redis.error_reply('INVALID_USER_ID')
end

if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
  return {0, n} -- already enrolled; no writes
end

if n == 0 then
  return {1, n} -- sold out; no writes
end

redis.call('DECR', remainingKey)
redis.call('SADD', enrolledKey, userId)
return {2, n - 1} -- success
~~~

Conditions are checked **before writing**, limiting partial side effects from wrong-type data. Still, this is a lab example: production needs ID bounds, tenant authentication, invariant checks, and cross-source handling. Once writing starts, Redis does not roll back on unexpected runtime errors.

Result code convention:

| Code | Meaning | Seat decremented? |
|---:|---|---|
| `0` | User already in Set | No |
| `1` | No seats left | No |
| `2` | Newly enrolled successfully | Yes, minus 1 |

Error replies are distinct from these three business statuses; applications must parse cleanly.

### 9.2. Converting to Function Library Version 1

With Redis Functions, define a library and register the function:

~~~lua
#!lua name=course_enrollment_v1

redis.register_function('reserve_course_v1', function(keys, args)
  if #keys ~= 2 or #args ~= 1 then
    return redis.error_reply('INVALID_ARGUMENTS')
  end

  local remainingKey = keys[1]
  local enrolledKey = keys[2]
  local userId = args[1]

  if not userId or userId == '' then
    return redis.error_reply('INVALID_USER_ID')
  end

  if redis.call('TYPE', remainingKey).ok ~= 'string' then
    return redis.error_reply('MISSING_OR_INVALID_REMAINING')
  end

  local memberType = redis.call('TYPE', enrolledKey).ok
  if memberType ~= 'set' and memberType ~= 'none' then
    return redis.error_reply('INVALID_ENROLLED_TYPE')
  end

  local n = tonumber(redis.call('GET', remainingKey))
  if not n or n < 0 or n % 1 ~= 0 then
    return redis.error_reply('INVALID_REMAINING_VALUE')
  end

  if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
    return {0, n}
  end
  if n == 0 then
    return {1, n}
  end

  redis.call('DECR', remainingKey)
  redis.call('SADD', enrolledKey, userId)
  return {2, n - 1}
end)
~~~

Key differences:

- Source must be **deployed** once to Redis via `FUNCTION LOAD`.
- Clients call the registered function name without sending Lua source per request.
- The library is managed by Redis for replication/persistence as discussed.
- Versioned names `reserve_course_v1` and `course_enrollment_v1` aid canary/rollback.
- Code must still validate types/branches and gets no auto-rollback after writes.

### 9.3. Calling the Loaded Function

Once deployment verifies the library on a lab Redis:

~~~redis
SET app:lab:course:{redis101}:remaining 1
DEL app:lab:course:{redis101}:enrolled
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u42
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u42
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u43
GET app:lab:course:{redis101}:remaining
SMEMBERS app:lab:course:{redis101}:enrolled
~~~

Expected:

1. First `u42` receives `2`; remaining drops from 1 to 0.
2. Calling again for `u42` returns `0`, no further decrement.
3. `u43` sees sold out, returns `1`.
4. Remaining equals `0`; Set contains only `u42`.

In production, `SMEMBERS` can be expensive; this example uses a tiny Set purely for lab inspection.

### 9.4. Example Limitation: Retries and Data Versions

Retrying `FCALL reserve_course_v1` for **the same user** is protected by Set membership, yet if a user drops out and an old retry arrives later, invariants can shift. For **per-`requestId`** exactly-once semantics, store `requestId`/response inside the same atomic scope with an explicit lifecycle and TTL.

Never assume `{userId}` is always a sufficient idempotency key. For instance, a payment system handles multiple orders from the same user and needs idempotency tied to the request or order, not just user identity.

## 10. Release/Versioning: Zero-Downtime Deployment and Rollback

### 10.1. Why Version Functions?

When updating a live function, multiple Java application versions run simultaneously during rolling deployments. Changing argument semantics or return codes under the same name breaks older clients.

A simple convention:

~~~text
Library v1: course_enrollment_v1
Function v1: reserve_course_v1

Library v2: course_enrollment_v2
Function v2: reserve_course_v2
~~~

Function names must be **unique** in Redis's function registry. Explicit versioned names allow parallel deployment, shifting clients to v2 only after library v2 is ready.

If internal code changes while API/semantics stay strictly backward compatible, `FUNCTION LOAD REPLACE` on an existing library may be considered, bearing in mind it **replaces the whole library**. Know every caller, versioning policy, and rollout step so active clients never lose functions.

### 10.2. Phased Safe Deployment Process

<escape>**Phase 0 — Preparation:**</escape>

- Store Lua source and release metadata alongside app code or in a controlled artifact repository.
- Version library source, `KEYS`/`ARGV` contract, reply codes, schemas, and required permissions.
- Unit-test all branches: missing keys, wrong types, sold out, duplicates, invalid counters, concurrent clients.
- Verify Redis version, distribution, standalone/Cluster topology, ACLs, and `FUNCTION LOAD` support.

<escape>**Phase 1 — Staging:**</escape>

- Load library v2 in staging/test Redis using authorized deploy credentials.
- Verify `FUNCTION LIST`, `FUNCTION STATS`, and `FCALL` on lab keys.
- Run load/concurrency tests and check invariants, p95/p99 latency, and error rates.
- Perform controlled restart/failover tests matching actual persistence and replication setups.

<escape>**Phase 2 — Deploy Server Before Client:**</escape>

- In Cluster, ensure all primaries serving relevant requests hold the loaded library/compatible version.
- Verify replica/failover readiness so no node lacks v2.
- Never shift Java traffic to v2 without proof that every execution target has v2.

<escape>**Phase 3 — Canary:**</escape>

- Route a small percentage of requests to `reserve_course_v2` behind a feature flag.
- Monitor errors, latency, invariants, data state, replication lag, and timeouts.
- Keep v1 active for rapid client-side rollback.

<escape>**Phase 4 — Cutover:**</escape>

- Ramp v2 traffic after acceptance criteria PASS.
- Keep monitoring legacy clients throughout the rolling deployment window.
- Have a recovery plan if failover lands on a node missing the function.

<escape>**Phase 5 — Cleanup:**</escape>

- Delete library v1 only when zero clients/cron/background jobs still call it.
- Archive artifacts for audit or rollback per policy.
- Never run `FUNCTION FLUSH` when you only want to retire one specific library.

### 10.3. Comparing Script Updates vs. Function Updates

| Aspect | Scripts using EVALSHA | Functions |
|---|---|---|
| Introducing new code version | Deploy new Java artifact/source; optionally preload with `SCRIPT LOAD` | Deploy new library via `FUNCTION LOAD` |
| Client version selection | Select corresponding SHA/source | Call v1/v2 function name |
| Node missing code | `NOSCRIPT`; client can resend source | `FCALL` fails with missing function; needs deploy/recovery process |
| Rollback | Revert Java/client to old source/SHA | Point client back to still-loaded v1 function |
| Removing old version | Let cache expire/flush per procedure | `FUNCTION DELETE library` when no callers remain |
| Privilege model | No admin deploy needed per request; `EVAL` still follows ACLs | Loading/replacing libraries is a privileged deploy action |
| Compatibility risk | Old/new SHAs can coexist | Function name/schema/reply versions must remain compatible |

**Never fall back silently** from function v2 to v1 if data has migrated and v1 semantics are no longer safe. Fallback is valid only when designed as a safe rollback path for current data state.

### 10.4. Code Rollback vs. Data Rollback

If v2 wrote a new schema or changed key semantics, simply switching back to `FCALL reserve_course_v1` will not guarantee correctness. Plan v1/v2 data migrations, rollback windows, compatible readers/writers, and key-contract checks.

For major changes, use distinct versioned keys or revisions rather than overwriting v1 data in ways older clients cannot read.

## 11. Redis Cluster: Libraries, Script Cache, and Key Slots

Redis Cluster partitions keys across hash slots. A script or function running on one node is not a cluster-wide transaction. Multi-key operations must route validly and generally share **the same slot**.

Example:

~~~text
app:lab:course:{redis101}:remaining
app:lab:course:{redis101}:enrolled
                ^------^
              same hash tag
~~~

Verify hash slots when connected to Redis Cluster:

~~~redis
CLUSTER KEYSLOT app:lab:course:{redis101}:remaining
CLUSTER KEYSLOT app:lab:course:{redis101}:enrolled
~~~

Both results must match. In `EVAL`/`FCALL`, explicitly declare **all keys** via `KEYS`; never construct dynamic keys in Lua and reach across slots.

### 11.1. Deploying Function Libraries Across Nodes

In a Cluster, apps may route `FCALL` to keys across many slots, so the function must be **present on every primary serving those slots**. Loading on one primary does not automatically deploy to all other primaries.

A proper deployment procedure should:

1. Enumerate primaries/shards via authorized Cluster management tools.
2. Load or verify the library on **every involved primary** via the approved pipeline.
3. Verify library presence on nodes and replicas needed for failover.
4. Smoke-test `FCALL` on lab keys across representative slots.
5. Reconcile libraries after adding nodes, replacing nodes, or failovers.
6. Ensure Cluster clients route commands using the official key list.

Do not force an entire company's keys into one global hash tag just to make Lua easy: doing so creates hotspots and defeats sharding.

### 11.2. SHA Cache Is Per-Node State

Even after a SHA executes on node A, node B may not have it. Apps using `EVALSHA` in Cluster must handle `NOSCRIPT` **per target node**, not via a global `scriptLoaded=true` boolean.

`SCRIPT EXISTS` checks one specific node. In Cluster, client metadata must track topology/nodes—or simply recover from `NOSCRIPT` using bundled source.

### 11.3. Replicas May Not Have Received New Libraries Yet

Function libraries replicate via Redis mechanisms, yet replication is usually asynchronous. If failover happens right after `FUNCTION LOAD`, verify **the newly promoted primary received the library**. Never assume a promotion always retains every deployment recently acknowledged on the old primary.

A post-failover smoke test can inspect `FUNCTION LIST` and run a probe on a test key; in production, never probe with writes against live business keys.

## 12. Java/Jedis: Calling Scripts and Functions Safely

### 12.1. Java Pattern for EVAL When Source Is Available

Jedis example calling `EVAL` to increment a counter below a limit, using one key and a short embedded Lua snippet:

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;

public class LuaCounterExample {
    private static final String KEY = "app:lab:lua:java:counter";

    private static final String LUA =
        "local raw = redis.call('GET', KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local n = tonumber(raw); " +
        "if not n then return redis.error_reply('invalid counter') end; " +
        "if n >= tonumber(ARGV[1]) then return 0 end; " +
        "redis.call('INCR', KEYS[1]); return 1";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(KEY, "0");

            Object result = jedis.eval(
                LUA,
                List.of(KEY),
                List.of("3")
            );

            System.out.println(result);   // 1
            System.out.println(jedis.get(KEY)); // "1"

            jedis.del(KEY);
        }
    }
}
~~~

Result codes:

- `1`: counter incremented.
- `0`: limit reached; not incremented.
- `-1`: key not initialized.

This is **illustrative Jedis code** with common overloads. Jedis APIs vary by version; verify against your project dependencies.

### 12.2. EVALSHA + NOSCRIPT Fallback

Clients usually prefer `EVALSHA` to avoid resending source. Conceptual flow:

~~~text
source = read Lua script from release artifact (never fetch from Redis)
sha = SHA1(source) or SCRIPT LOAD result

try:
    EVALSHA sha numkeys keys args
catch NOSCRIPT:
    EVAL source numkeys keys args

If network timeout:
    DO NOT treat identically to NOSCRIPT
    Verify idempotency before retrying business action
~~~

Key insight: `NOSCRIPT` confirms the server **lacked cached code for that SHA**; a timeout leaves execution unknown. Thus falling back to source on `NOSCRIPT` is generally safe, whereas retrying business writes after a timeout requires strict controls.

A Java client can manage script loading/fallback automatically, yet the library cannot guarantee exactly-once event semantics. When idempotency is required, store request IDs and processed markers inside the same atomic scope.

### 12.3. FCALL from Java

For Functions, the app passes the function name, key list, and arguments. Conceptual shape:

~~~text
functionName = "reserve_course_v1"
keys = [
  "app:lab:course:{redis101}:remaining",
  "app:lab:course:{redis101}:enrolled"
]
args = ["u42"]

FCALL functionName 2 keys[0] keys[1] args[0]
~~~

With Jedis, check the `fcall` overload or command API **of your exact version**; do not assume identical `fcall` signatures across all Jedis releases. Redis Cluster clients need the key list to route commands properly.

If `FCALL` reports missing function, treat it as a **deployment/readiness failure**, not something to patch by running `FUNCTION LOAD` under a normal runtime app account mid-request. Keep deployment and runtime privileges separate.

### 12.4. Application Startup and Health Checks

A readiness check can:

1. Verify endpoint reachability, auth/TLS, and compatible Redis version.
2. Check `FCALL`/`FUNCTION LIST` support if the app requires Functions.
3. Verify expected versioned libraries/functions are deployed on target primaries.
4. Validate response schema with a **read-only** function where permitted.
5. Never write to production business keys inside health checks.
6. If a required function is missing, **fail fast** or withhold traffic rather than silently calling an older v1.

For `EVALSHA` scripts, readiness checks do not need to warm every node's cache; what matters is bundling the source in the app and thoroughly testing `NOSCRIPT` fallback.

## 13. Permissions, Safety, and Server-Side Logic Limits

### 13.1. Separating Deploy Privileges from Runtime Privileges

Production environments typically distinguish two roles:

- **Deployment/maintenance:** loads or replaces libraries via `FUNCTION LOAD`, deletes/swaps libraries, runs backup/restore per procedure.
- **Runtime:** invokes `EVALSHA`/`EVAL` or `FCALL`/`FCALL_RO` on permitted keys.

Never grant Redis admin accounts to every Java service just to call `FCALL`. Redis ACLs restrict commands and key patterns, and permission behavior when Lua runs internal Redis commands must be tested on your real distribution.

Some inspection commands may be blocked by ACLs:

~~~redis
ACL WHOAMI
FUNCTION LIST
FUNCTION STATS
~~~

If you get `NOPERM`, do not assume a feature is missing; verify ACL policy with administrators. Never embed admin passwords, `ACL SETUSER`, or `FUNCTION LOAD` into regular requests to "fix" permission errors.

### 13.2. Access Only Declared Keys

In both `EVAL` and `FCALL`, keys must be passed via the official key list. Never build dynamic keys from args inside Lua to reach other slots:

~~~lua
local userId = ARGV[1]
local dynamicKey = 'user:' .. userId .. ':balance'
return redis.call('GET', dynamicKey) -- undeclared key
~~~

Instead, resolve the validated namespace/tenant key in the application and pass it in `KEYS[1]`. In Redis Cluster, same-hash-slot rules apply to keys needing atomic single-node execution.

### 13.3. Read-Only Functions and Replicas

Read-only Function libraries can register the `no-writes` flag:

~~~lua
#!lua name=lab_reader_v1

redis.register_function{
  function_name = 'lab_get_counter_v1',
  callback = function(keys, args)
    if #keys ~= 1 then
      return redis.error_reply('one key required')
    end
    return redis.call('GET', keys[1])
  end,
  flags = {'no-writes'}
}
~~~

Once loaded on supporting Redis with proper ACLs:

~~~redis
FCALL_RO lab_get_counter_v1 1 app:lab:function:counter
~~~

`no-writes` functions cannot sneak writes onto replicas. Remember replicas receive data **asynchronously**, so a replica read can be stale; never use a replica read-only function to make seat-reservation decisions requiring latest state.

### 13.4. Long-Running Scripts Can Stall the Server

Scripts/Functions running large Lua loops or heavy multi-element operations block other requests. Commands like `SCRIPT KILL` and `FUNCTION KILL` have limits, especially once writes have occurred; never assume you can safely kill running logic while preserving data.

Essential safeguards:

1. Bound key counts, element counts, argument sizes, and loop iterations.
2. Avoid scanning the entire keyspace or iterating millions of members inside scripts.
3. Validate types, schemas, and preconditions **before writing**.
4. Perform code reviews, load tests, and latency monitoring on releases.
5. Offload long tasks like HTTP, email, or reporting to app workers/queues instead of Lua.

## 14. CI/CD: Source Management and Release Quality

### 14.1. Every Release Needs an Explicit Contract

Example metadata stored alongside app/deployment artifacts:

~~~text
Release:             course-enrollment-2.1
Redis compatibility: tested distribution + version
Library:             course_enrollment_v2
Function:            reserve_course_v2
Input:               KEYS[1]=remaining, KEYS[2]=enrolled, ARGV[1]=userId
Output:              [code, remaining], code=0/1/2
Side effects:        DECR remaining and SADD enrolled when eligible
Invariant:           remaining >= 0; no duplicate enrollment per user
Cluster:             both keys share a hash slot
Rollback:            v1 remains present and schema-compatible
~~~

Script SHAs or library checksums aid build traceability. Yet a SHA **does not document semantics**, and a versioned function name alone does not prove the server runs the exact release source.

### 14.2. Pre-Deployment Verification Steps

| Step | What to confirm |
|---|---|
| Lua review | No dynamic key synthesis, bounded non-blocking loops |
| Test cases | Missing/wrong-type keys, duplicates, sold out, invalid inputs |
| Concurrency | Multiple competing clients preserve invariants |
| Cluster | Same-slot keys, library deployed on all required primaries |
| ACL | Runtime holds least-privilege function/command/key permissions |
| Persistence | Restart under real RDB/AOF config; verify code and data |
| Failover | Library present on new primary; replication-lag window handled |
| Latency | p95/p99 script runtime, CPU, QPS, and contention |
| Rollback | v1 still works on reversible data; not deleted prematurely |
| Observability | Alerts on `NOSCRIPT`, missing function, errors, and timeouts |

### 14.3. Avoid 100 App Pods All Deploying Functions on Startup

If every Java pod runs `FUNCTION LOAD REPLACE` at boot, concurrent pods fight over library loads, risking version races and messy rollouts.

Better approach:

1. Let a deployment controller/ops pipeline load libraries.
2. Verify every primary/shard holds the expected version.
3. Run integration smoke tests on test keys.
4. Shift v2 apps to ready/canary.
5. Keep library v1 until all legacy clients drain.
6. Clean up the old library only after the rollback window closes.

`FUNCTION LOAD REPLACE` must be reviewed like a server-side code release; it can drop or alter functions in an existing library.

## 15. Real-World Errors and Diagnostics

| Symptom | Likely cause | Mitigation |
|---|---|---|
| `EVALSHA` returns `NOSCRIPT` | Target node cache lacks digest | Send source via `EVAL`/`SCRIPT LOAD` |
| `FCALL` reports missing function | Library undeployed, wrong name/version, failover | Check `FUNCTION LIST` and release inventory |
| `FUNCTION LOAD` reports duplicate library | Library with same name exists | Deploy new version or controlled `REPLACE` |
| Runtime `NOPERM` | ACL denies command/key | Fix least-privilege ACLs; never default to admin |
| `CROSSSLOT` | Keys fall in different slots | Hash-tag along aggregate boundary |
| Script errors after writing | No automatic rollback | Validate before writing; reconcile data |
| Java times out | Reply lost, write may have applied | Idempotency; avoid blind retries |
| Replica has code but stale data | Replication lag or older persistence state | Compare `INFO replication`/`persistence` |
| Function missing after failover | Replica lagged code or topology unverified | Run deploy verification on new primary |
| v2 client misparses reply | New function changed response schema | Version replies and maintain compatibility |
| Slow script raises p99 | CPU-bound script or large scans | Bound inputs/loops; benchmark |
| Old function deleted too early | Cleaned up before clients drained | Verify callers and rollback window |
| `EVALSHA` fails after Redis restart | Assumed script cache was durable | Implement `NOSCRIPT` fallback |
| Data differs after Redis restart | RDB/AOF behind SLA expectations | Review persistence/backup config and reconcile |
| Multi-key script fails | Under-declared `KEYS` or mismatched slots | Declare all keys; check `CLUSTER KEYSLOT` |

### 15.1. NOSCRIPT Is Not Like a Timeout

`NOSCRIPT` confirms **the server had no cached source for that SHA to execute the `EVALSHA`**. Falling back to source here differs fundamentally from retrying a call that already executed and dropped its reply.

On a **network timeout**, the client cannot tell if the server applied mutations. Never automatically resend non-idempotent `INCR`, `DECR`, or billing functions solely due to a timeout. Use `requestId`/idempotency and state reconciliation.

### 15.2. Code Availability Is Not Data Replication State

A node may hold the right library version while lagging on latest key writes—or hold relatively recent data while missing a freshly deployed function. Track them separately:

- **Code availability/version** on relevant primaries and replicas.
- **Data replication/persistence state** against SLAs.

A clean `FUNCTION LIST` does not prove data is synced, and a successful `GET` does not prove every function is deployed.

## 16. Operational Monitoring and Metrics to Track

When authorized, inspect:

~~~redis
INFO server
INFO replication
INFO persistence
INFO commandstats
INFO memory
FUNCTION LIST
FUNCTION STATS
SLOWLOG GET 10
LATENCY LATEST
~~~

| Command/source | What to examine |
|---|---|
| `INFO server` | Redis version, mode, process info |
| `INFO replication` | Primary/replica state, lag, and links |
| `INFO persistence` | RDB/AOF status, saves/rewrites, errors |
| `INFO commandstats` | Call counts and duration per command family |
| `FUNCTION LIST` | Whether libraries/functions exist on the node |
| `FUNCTION STATS` | Functions engine status/metrics |
| `SLOWLOG` | Server-side command durations exceeding threshold |
| `LATENCY LATEST` | Tracked latency spikes when enabled |
| Java client metrics | RTT, pool wait, retry counts, errors, p95/p99 |

`SLOWLOG` excludes network time, connection pool wait, and Java request prep. Slow requests can originate in client pools, failovers, Redis CPU, persistence, or slow Lua.

Additional metrics to track: `NOSCRIPT` rate per node; missing-function errors; primaries verified at the expected library version; `FCALL` latency; script runtime; post-failover data discrepancies; retry counts; and invariant violations.

Never log sensitive parameters carelessly into observability tools. Running `MONITOR` on busy traffic adds heavy overhead and exposes data.

## 17. Restart, Failover, and Rollback Test Plan

The steps below are **staging/lab test scenarios**, not instructions for unapproved production restarts.

### 17.1. Testing EVALSHA After Cache Miss

1. Prepare a simple Lua script, run `SCRIPT LOAD` on a lab Redis, and record the digest.
2. Run `SCRIPT EXISTS sha` to confirm presence on the test node.
3. Run `EVALSHA sha ...` and check data output.
4. Only on the test instance, run `SCRIPT FLUSH` or a planned Redis restart.
5. Re-run `SCRIPT EXISTS sha` / `EVALSHA sha ...`; expect `NOSCRIPT`.
6. Use the source to run `EVAL` or `SCRIPT LOAD` again and confirm recovery.
7. Check whether data survived **via RDB/AOF**, separately from conclusions about the script cache.

Never run `SCRIPT FLUSH` on instances shared with other apps using `EVALSHA`.

### 17.2. Testing Functions Across Restarts

1. On staging with known persistence config, load `lab_counter_v1` via the deployment process.
2. Check `FUNCTION LIST`, run `FCALL`, and read the counter.
3. Perform a controlled staging Redis restart.
4. Verify the function library and data after recovery against actual snapshots/logs.
5. Contrast with another lab **without persistence** to see configuration impact; never claim libraries are immortal in every setup.
6. Record persistence windows/checkpoints, source versions, and reconciliation counts.

### 17.3. Testing Failover with Replication Lag

1. Set up primary + replica in a lab and observe `INFO replication`.
2. Deploy Function v2 to the primary through the approved process.
3. Wait for replica readiness and record lag.
4. Issue several `FCALL` writes while recording request IDs and expected outcomes.
5. Trigger a failover **in the lab only**.
6. Inspect library and data on the new primary; run smoke tests.
7. Reconcile writes near failover to observe the data-loss window.
8. Verify how the client discovers the new primary and handles timeouts without double-writing.

Pass criteria measure **code + data recovery per design**, not merely `PING` returning `PONG`.

### 17.4. Testing v2-to-v1 Rollback

1. Deploy `course_enrollment_v1` and `course_enrollment_v2` side-by-side with distinct function names.
2. Route a slice of test requests to v2 via a feature flag.
3. Compare invariants, schemas, reply codes, and latency.
4. Flip the flag back to v1 while data remains compatible.
5. Verify zero clients/jobs still call v2 before cleanup.
6. Run `FUNCTION DELETE` on **the specific library only**, never instance-wide `FUNCTION FLUSH`.
7. Retain source and validate data after rollback.

**Logic** rollback does not undo data changes v2 already wrote. If v2 migrated schemas, pair rollback with a migration/compatibility plan.

## 18. Practice Exercises

Run on a learning Redis using only keys prefixed `app:lab:`. Restart/failover/flush steps require an isolated staging environment that never touches shared Redis instances.

### Exercise 1 — Separating Cache, Library, and Dataset

Build a three-column table: script cache, Function library, key/value data. For **client disconnect**, **restart**, **SCRIPT FLUSH**, **FUNCTION FLUSH**, and **failover**, note what can change in each column.

**Task:** explain why these events are not equivalent and why having a cached SHA does not prove data is persisted.

### Exercise 2 — SCRIPT LOAD, EXISTS, and EVALSHA

~~~redis
SET app:lab:lua:ex2 0
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
~~~

Capture the real SHA from output and invoke `SCRIPT EXISTS` and `EVALSHA` with it.

**Task:** describe `NOSCRIPT` fallback and contrast it with timeouts where replies drop. Never pass literal `<sha>` as a digest.

### Exercise 3 — Versioned Function Library

Load sample library `lab_counter_v1` on a lab Redis supporting Functions. Run:

~~~redis
SET app:lab:function:counter 0
FCALL lab_inc_one_v1 1 app:lab:function:counter
FUNCTION LIST
FUNCTION STATS
GET app:lab:function:counter
~~~

**Task:** distinguish library name from function name, verify deployed code, and inspect updated data. Skip loading if the current Redis/ACL disallows Functions.

### Exercise 4 — Code Replication vs. Write Effects

A script runs `DECR remaining` and `SADD enrolled userId`.

**Task:** diagram the primary → replica flow and compare with how Redis handles script cache vs. Function libraries. Analyze why replication of effects does not require replicas to share an `EVAL` SHA to update data.

### Exercise 5 — Enrolling Without Exceeding Capacity

Initialize:

~~~redis
SET app:lab:course:{redis101}:remaining 1
DEL app:lab:course:{redis101}:enrolled
~~~

Call `reserve_course_v1` twice for `u42` and once for `u43` after loading the library.

**Task:** explain the three reply codes, inspect the Set and counter, and explain why a duplicate user does not decrement another seat. Then analyze why timeouts may still require a dedicated `requestId`.

### Exercise 6 — Testing Script Runtime Errors

~~~redis
SET app:lab:lua:not-number xyz
DEL app:lab:lua:flag
EVAL "redis.call('SET', KEYS[1], 'written'); return redis.call('INCR', KEYS[2])" 2 app:lab:lua:flag app:lab:lua:not-number
GET app:lab:lua:flag
~~~

**Task:** show that the first write persisted despite `INCR` failing. Write a version that checks the second key's type and data **before writing** the first key.

### Exercise 7 — Hash Slots and Cluster Deployment

~~~redis
CLUSTER KEYSLOT app:lab:course:{redis101}:remaining
CLUSTER KEYSLOT app:lab:course:{redis101}:enrolled
~~~

**Task:** explain why both keys share a slot; why loading a library on one primary does not prove all primaries hold it; and plan library checks across resharding/failover.

### Exercise 8 — Function Backup and Restore

Plan `FUNCTION DUMP` and `FUNCTION RESTORE` for staging with safely stored binary backups.

**Task:** explain collision modes, differences between function archives and dataset backups, post-restore verification, and why you should not run `FUNCTION FLUSH` before verifying the plan.

### Exercise 9 — Canary Rollout v1 → v2

Suppose Function v2 changes enrollment rules and adds a new error code.

**Task:** order the steps for library deploy, smoke test, feature flag, canary, monitoring, rollback, and v1 cleanup; state when flipping the flag back to v1 becomes unsafe.

### Exercise 10 — Assessing Durability

An `FCALL` succeeded on the primary while a replica lagged; immediately afterward, the primary crashed.

**Task:** list possible states on the new primary, the roles of RDB/AOF, backups, and reconciliation; explain why using Functions instead of `EVAL` does not eliminate the async replication window.

## 19. Self-Check Questions

1. How do `EVAL` and `EVALSHA` differ in transmitting source?
2. Why does `SCRIPT LOAD` return a SHA1 without creating a durable script artifact?
3. What does `NOSCRIPT` prove, and what does it not prove?
4. Is `SCRIPT EXISTS` on node A sufficient to draw conclusions about node B in Cluster?
5. How do Redis 7+ instances replicate Lua write effects conceptually?
6. Why don't replicas necessarily re-run the exact script source to sync data?
7. How are Function libraries distinct from key/value data and the script cache?
8. What do RDB/AOF recover, and why don't they guarantee every acknowledged write is durable?
9. When `FUNCTION LOAD` succeeds on a primary, are replicas guaranteed to have it instantly?
10. How do `FUNCTION DUMP`/`FUNCTION RESTORE` differ from Redis dataset backups?
11. How can `FUNCTION LOAD REPLACE` break older clients?
12. Why do function names, library names, and source checksums all matter for versioning?
13. When must two function versions coexist simultaneously?
14. What requirement applies to keys of a multi-key script in Redis Cluster?
15. Why don't Redis Functions form distributed transactions across two shards?
16. How do read-only functions and `FCALL_RO` differ from writing `FCALL`?
17. Why can reading from a replica return stale state even when the function succeeds without error?
18. Do scripts/functions auto-rollback writes executed before a runtime error?
19. Why can retrying a `DECR` after a timeout deduct an extra seat?
20. Which metrics should be checked before shifting canary traffic onto Function v2?
21. How do `SCRIPT FLUSH` and `FUNCTION FLUSH` differ in what they delete?
22. Why shouldn't every runtime service hold library-deployment permissions?
23. How can a long-running Function hurt p95/p99 latency for other clients?
24. When recovering after failover, why must both code versions and data states be verified?
25. When is a script with `NOSCRIPT` fallback more reasonable than deploying Redis Functions?

## 20. Decision Table and Principles to Remember

| Primary need | Mechanism / practice |
|---|---|
| Simple operation with an atomic primitive | Prefer `INCR`, `SET NX EX`, `SADD`… |
| Small Java-managed Lua logic | `EVAL`/`EVALSHA` + release-bundled source + `NOSCRIPT` fallback |
| Long-lived server-side logic shared across clients | Redis Functions, versioned libraries/functions, and CI/CD |
| Replicating logic-driven data mutations | Understand **replication of effects**, monitor replicas |
| Recovering from restarts | RDB/AOF and restore drills; do not rely on script cache |
| Cluster rollouts | Deploy/verify across all primaries; multi-key calls share slot |
| Function reads on replicas | `FCALL_RO` with `no-writes` where supported; tolerate replica lag |
| Preventing double updates | Idempotency keys, controlled retries, authoritative stores |
| Zero-downtime code changes | Deploy server before client, separate versions, canary, conditional rollback/cleanup |
| Incidents or latency spikes | `INFO`, `FUNCTION STATS`, `SLOWLOG`, app metrics, and reconciliation |

**Key takeaway:** `EVAL`/`EVALSHA` rely on client/deployment-managed source and **a volatile script cache**; Redis Functions manage **server-side libraries** deployed, replicated, and persisted per Redis mechanisms. **Replicating write effects** does not mean replicating script sources, and **persisting Function libraries** does not guarantee business data survives every crash. Whether choosing scripts or functions, account for key slots, pre-write checks, idempotency, ACLs, latency, versioning, RDB/AOF, replication, and failover plans. One atomic call never creates a durable cross-service transaction.
