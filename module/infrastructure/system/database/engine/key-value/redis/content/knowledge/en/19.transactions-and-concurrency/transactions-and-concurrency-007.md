# Comparing Transactions, Single Commands, Pipelining, and Server-Side Code in Redis

## 1. Opening Scenario: Multiple Clients Modifying Data Concurrently

Redis is a key-value data system featuring String, Hash, Set, Sorted Set, and Streams data structures, TTL, replication, and clustering. Redis typically serves many concurrent connections; at any moment, a Java application may have hundreds of requests reading or updating related keys.

Consider a class-enrollment service with two keys:

~~~text
app:lab:class:{redis101}:remaining  = "1"
app:lab:class:{redis101}:enrolled   = Set containing user IDs
~~~

Two students register simultaneously when only **one** seat remains. If each request executes:

~~~text
GET remaining
If remaining > 0:
    DECR remaining
    SADD enrolled userId
~~~

both clients can read `remaining=1` before either decrements the seat count. The result is `-1` remaining seats or an enrollment state inconsistent with seat capacity.

To handle this properly, distinguish Redis's mechanisms:

- **Single command**: a command such as `DECR`, `SADD`, or `SET ... NX EX` executes as one atomic operation within Redis's command-processing scope.
- **Pipelining**: sending multiple commands back-to-back without waiting for each reply to reduce network overhead; **does not** turn them into an atomic transaction.
- **Transactions**: `MULTI` / `EXEC` tells Redis to execute a list of commands consecutively without interleaving other clients' commands during `EXEC` execution; can be paired with `WATCH` for optimistic-locking contention control.
- **Server-side code**: Redis Lua scripts via `EVAL`/`EVALSHA` or Redis Functions via `FCALL` can perform **condition checks and updates** in a single server-side execution turn.

These mechanisms can be **combined**. For example, an application may pipeline unrelated read commands, or pipeline `MULTI`, queued commands, and `EXEC` to save round trips. However, correctness comes from **the commands and transaction/script semantics**, not from calling a client library method named `pipeline`.

After this lesson, you can:

1. Distinguish atomicity, isolation, application consistency, durability, and network latency.
2. Choose single commands when Redis already offers an atomic primitive like `INCR` or `SET NX EX`.
3. Understand `MULTI` / `EXEC`, `DISCARD`, `WATCH`, and the **no automatic rollback** limitation.
4. Use pipelining for its true purpose while accounting for batch size, reply ordering, and memory.
5. Design short Lua scripts or Redis Functions to solve check-then-write.
6. Identify race conditions, retries, timeouts, TTL issues, cluster hash slots, and key ownership.
7. Apply Java/Jedis examples to a safer design and measure p95/p99.

## 2. Terms That Must Be Understood Precisely

### 2.1. Atomicity of One Command Does Not Equal an Atomic Workflow

In Redis's typical execution model, a command is processed to completion without commands from other clients interleaving between internal steps of **that command itself**. For example, two clients calling `INCR counter` will increment twice when both succeed, rather than both reading the stale value and overwriting each other.

However, if a business operation consists of:

~~~text
GET counter
Compute in Java
SET counter newValue
~~~

then **those three steps** are not atomic together, even though `GET` and `SET` individually are each processed atomically as separate Redis commands.

### 2.2. Isolation: Which Commands Can Observe Intermediate Results?

- With **a single Redis command**: there is no window for another client's command to interleave mid-execution.
- With **a plain pipeline of normal commands**: other clients' commands **can** execute between commands in your workflow; pipelining makes no isolation promise for the group.
- With **`MULTI ... EXEC`**: Redis runs the queued commands in the transaction as a sequence uninterrupted by other clients' commands during `EXEC`.
- With **Lua/Functions**: the server processes logic inside a script/function atomically with respect to commands from other clients, within the execution model and permitted APIs.

Isolation here **does not** mean Redis transactions behave like relational databases with full rollback and multiple isolation levels.

### 2.3. Durability, Replication, and Acknowledgements Are Separate Concerns

Redis provides RDB, AOF, replication, and failover. A successful `EXEC` or `EVAL` does not automatically prove changes were durably written to disk or acknowledged by replicas according to enterprise SLAs.

If your application demands high durability/consistency, configure persistence, replication, backups, and appropriate acknowledgment mechanisms; never label `MULTI/EXEC` as "full ACID" equivalent to a durable transactional database.

### 2.4. Business Consistency Must Be Designed

If the invariant is:

~~~text
remaining >= 0
and a user cannot enroll twice
and remaining + cardinality(enrolled) = capacity
~~~

Redis **does not know that invariant on its own**. A transaction containing `DECR` and `SADD` can still write invalid state if the application failed to check duplicate users or available seats. You must choose conditions carefully and keep the checks and writes within the same operation.

## 3. Comparison Table of the Four Mechanisms

| Criterion | Single Command | Pipeline | MULTI/EXEC | Lua Script / Redis Function |
|---|---|---|---|---|
| Primary goal | Built-in atomic primitive | Reduce round trips | Execute command group consecutively | Server-side conditional logic |
| Unit of execution | One command | Multiple independent commands | Queued commands, run at `EXEC` | One server-side logic block |
| Isolation for **the whole group**? | No group | **No** | **Yes**, during the EXEC phase | **Yes**, during script/function execution |
| Read intermediate results to branch on server? | Only within what the command itself supports | No; client normally receives replies later | No direct client `if` branching inside MULTI | **Yes**, supports `if` / checks / bounded loops |
| Roll back earlier writes if a later command errors at runtime? | Not applicable | **No** | **No** | **No** |
| Reduces multi-command round trips? | One RTT per command | **Yes** | Not inherently if waiting per `QUEUED`; can be pipelined | **Yes**, typically one EVAL/FCALL request |
| Automatic safe retry support? | Depends on command/idempotency | Not by default | Not by default; WATCH can retry on contention | Not by default; must design idempotency |
| Complexity | Low | Low–Medium | Medium | Medium–High |
| Watch out for | Don't split atomic primitives | Not a transaction | WATCH aborts, runtime errors don't roll back | Blocks server if slow; errors don't roll back |

**Quick rule of thumb:** pipelining is **network transport optimization**, transactions are **isolated command groups**, Lua/Functions are **conditional logic placed right next to the data**, and single commands are the first choice whenever a Redis primitive already solves the entire requirement.

## 4. Single Commands: Prefer Built-In Atomic Primitives

### 4.1. Read-Modify-Write Bugs and Replacing Them with INCR

Unsafe example:

~~~java
String old = jedis.get("app:lab:views");
long next = Long.parseLong(old) + 1L;
jedis.set("app:lab:views", Long.toString(next));
~~~

Two requests can both read 100 and both write 101. The final result is 101 instead of 102: a **lost update**.

Using a single command:

~~~redis
SET app:lab:views 100
INCR app:lab:views
INCR app:lab:views
GET app:lab:views
~~~

If both `INCR` commands succeed, the final value is **102**. Redis processes each `INCR` atomically; there is no need for `WATCH`, `MULTI`, or Lua just to increment a String counter.

Other primitives worth considering:

| Need | Suitable Core Command | Meaning |
|---|---|---|
| Decrement by 1 | `DECR key` | Atomically increment/decrement a counter in one command |
| Increment by N | `INCRBY key N` | Avoid GET–SET |
| Add unique member | `SADD set member` | Never creates duplicate members |
| Increment score | `ZINCRBY zset n member` | Atomically updates score |
| Set bit and see old value | `SETBIT key offset 1` | Single command returning previous bit |
| Create key if absent, with TTL | `SET key value NX EX seconds` | Existence check and TTL in one command |
| Fetch and delete String | `GETDEL key` (where supported) | Avoids race window between GET and DEL |
| Read and update TTL | `GETEX key ...` (where supported) | Reads value and adjusts expiry in one command |

**Being atomic does not mean infinite retries are safe.** If a client times out after `INCR` when Redis already incremented, retrying `INCR` can increment again. If an event must count **exactly once**, you need an idempotency key / business transaction design.

### 4.2. SET NX EX: Fewer Commands and Avoiding Keys Without TTL

~~~redis
SET app:lab:lease:job42 worker-a NX EX 30
~~~

The command returns `OK` if the key did not exist and was created; if it already exists, it usually returns nil. The 30-second TTL is set **inside the same command**, avoiding the crash window of separate `SETNX` and `EXPIRE` commands.

This can be part of a lease pattern, yet **does not automatically create a complete distributed lock** handling renewals, clock/GC pauses, fencing tokens, crashes, or failovers. When releasing a lease, check the **owner token**; never blindly `DEL` a key another worker may have acquired.

### 4.3. Single Commands Already Encapsulate Logic Java Was About to Write

Examples:

~~~text
Wrong: GET currentScore -> currentScore+5 -> ZADD new score
Better: ZINCRBY leaderboard 5 user42

Wrong: SISMEMBER group user42 -> if false then SADD group user42
Better: SADD group user42; inspect whether a new element was added
~~~

An atomic primitive is simpler, cuts round trips, and shrinks the race-condition surface. Only reach for transactions or scripts when invariants span multiple operations or conditions that built-in commands cannot express.

## 5. Pipelining: Network Optimization, Not Automatic Atomicity

### 5.1. Round-Trip Cost and Batching

When an application must read 100 keys over a network connection, calling sequentially:

~~~text
Send GET key1 -> wait for reply
Send GET key2 -> wait for reply
...
Send GET key100 -> wait for reply
~~~

pays many round-trip penalties. Pipelining lets the client **send commands consecutively without waiting for each reply**, then read replies in matching order.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    Note over J,R: Without pipeline
    J->>R: GET k1
    R-->>J: v1
    J->>R: GET k2
    R-->>J: v2
    Note over J,R: With pipeline
    J->>R: GET k1
    J->>R: GET k2
    R-->>J: v1
    R-->>J: v2
~~~

Pipelining is a **client-and-protocol communication/buffering technique**, not a Redis command named `PIPELINE`. The server still processes each command individually and returns individual replies. Therefore:

- Pipelining **does not** guarantee the whole batch succeeds or fails together.
- Pipelining **does not** create a point-in-time snapshot across multiple reads.
- Pipelining **does not** prevent other clients' commands from running between steps of your workflow.
- Pipelining **does not** let a client inspect an unreceived command reply to decide the next command in the same already-sent batch.
- Pipelining **does not** resolve disconnects occurring between sending the batch and reading replies.

### 5.2. Sensible Pipeline Use Cases

Used to push independent events:

~~~text
INCR app:lab:stats:pageA
INCR app:lab:stats:pageB
INCR app:lab:stats:pageC
~~~

All three `INCR`s are atomic single commands, so pipelining reduces network wait. Still, if one command hits the wrong data type, the others **do not roll back**.

For multi-key reads:

~~~text
GET profile:u1
GET profile:u2
GET profile:u3
~~~

pipelining works well for batching independent reads, though `u1` and `u3` may be observed at **different instants**, not as a consistent snapshot.

### 5.3. Pipelining Does Not Solve Read-Check-Write

Wrong:

~~~text
Pipeline:
  GET remaining
  DECR remaining
  SADD enrolled user42
~~~

The flaw is that `DECR` was sent before the client knew `GET`'s result; pipelining cannot safely evaluate `if remaining > 0`. Sending all three **does not keep seats non-negative**, and a client can decrement even when zero seats remain.

If the application needs conditions based on current values, use `WATCH` + retry or a server-side script/function.

### 5.4. Batch Size and Memory Overhead

Redis must buffer unread replies, so massive pipelines consume server/client RAM and inflate latency. Split work into moderate batches guided by measurements (e.g., hundreds to a few thousand commands depending on payload/QPS) instead of sending unbounded commands before reading replies.

Measure p95/p99, bytes transferred, throughput, connection count, and backpressure. Optimal batch size depends on RTT, response size, and server resources; no single batch size fits every system.

### 5.5. Pipelining Combines with Transactions

You can send `MULTI`, queued commands, and `EXEC` over a pipeline to avoid waiting for each `QUEUED` reply. **Isolation** still comes from `MULTI/EXEC`, **not from pipelining**. Replies must be parsed in exact order: `OK` for MULTI, `QUEUED` for each command, and the result array for EXEC.

## 6. MULTI and EXEC: Isolated Command Groups

### 6.1. Basic Syntax

~~~redis
MULTI
INCR app:lab:tx:counter
INCR app:lab:tx:counter
GET app:lab:tx:counter
EXEC
~~~

Inside a transaction:

1. `MULTI` starts command-queuing mode on the current connection.
2. Valid data commands return `QUEUED`; they **do not execute immediately**.
3. `EXEC` executes queued commands in order without other clients interleaving.
4. `EXEC`'s reply is a list of results corresponding to each queued command.

Deterministic example from clean state:

~~~redis
SET app:lab:tx:counter 0
MULTI
INCR app:lab:tx:counter
INCR app:lab:tx:counter
GET app:lab:tx:counter
EXEC
~~~

Corresponding `EXEC` output:

~~~text
1) (integer) 1
2) (integer) 2
3) "2"
~~~

Subsequent `INCR` and `GET` calls in the same transaction observe the effects of earlier commands in the list.

### 6.2. Transactions Have No Client `IF` Logic Over QUEUED Results

If a Java application calls `GET` inside `MULTI`, it normally receives a queued placeholder object **without the actual value** to compute a decision such as:

~~~text
MULTI
current = GET remaining
if current > 0:
    DECR remaining
EXEC
~~~

That is not valid directly executable Redis transaction syntax. `GET` only runs at `EXEC`, so its result cannot drive a client-side `if` branch **within the same unexecuted transaction**.

There are two primary ways to handle conditions:

- Read beforehand and guard with optimistic concurrency via `WATCH`, then `MULTI/EXEC`, retrying on conflict.
- Use server-side Lua/Functions to read and branch in one execution.

### 6.3. DISCARD and UNWATCH

~~~redis
MULTI
INCR app:lab:tx:counter
DISCARD
~~~

`DISCARD` drops the unexecuted transaction queue; `counter` is not incremented by the queued command. However, **DISCARD cannot undo an EXEC that already ran**.

`UNWATCH` clears `WATCH` key monitoring on the connection if you want to stop watching without calling EXEC. When returning connections to a pool, ensure WATCH/transaction state has been cleanly terminated.

## 7. Redis Transactions Do NOT Automatically Roll Back Runtime Errors

This is a critical distinction from many relational database systems.

### 7.1. Queue-Time Errors vs. Execution-Time Errors

A transaction can encounter:

- **Queue-time errors**: invalid syntax/argument count or other pre-EXEC errors. Redis flags the transaction as errored; `EXEC` reports `EXECABORT` and none of the queued commands run in that case.
- **Runtime errors at EXEC**: e.g., `INCR` on a String not holding an integer. Other commands in the same `EXEC` **can still execute**, and prior writes **are not rolled back**.

Lab example to run:

~~~redis
SET app:lab:tx:not-number hello
DEL app:lab:tx:other
MULTI
SET app:lab:tx:other completed
INCR app:lab:tx:not-number
GET app:lab:tx:other
EXEC
~~~

In `EXEC`'s output:

- `SET app:lab:tx:other completed` succeeds.
- `INCR app:lab:tx:not-number` errors because the value is not an integer.
- `GET app:lab:tx:other` still returns `completed`.

This is not an "all roll back if any command fails" transaction. Redis guarantees **no other client interleaves commands into `EXEC`'s execution sequence**, but **has no undo log/rollback for runtime errors**.

### 7.2. Consequences for Business Design

Never assume:

~~~text
MULTI
DECR remaining
SADD enrolled userId
EXEC
~~~

is a universally safe registration operation. The transaction runs both commands with no capacity or duplicate checks, and if one fails at runtime, the other can still write data.

Before using multi-key transactions, enforce data types, preconditions, and invariants. For complex operations, validate conditions **before writing** inside Lua/Functions or design compensation/recovery for errors.


## 8. WATCH: Optimistic Locking Under Multi-Client Contention

`WATCH` lets a client ask Redis to monitor changes on one or more keys **before** starting `MULTI`. If a watched key was modified before `EXEC`, Redis **cancels transaction execution**: `EXEC` returns nil/null instead of a result list.

### 8.1. Basic Flow

~~~text
WATCH key
current = GET key
Compute decision with current on the client
MULTI
  write commands
EXEC
If EXEC == nil:
    contention occurred, re-read and retry with bounds
If EXEC returns a result list:
    inspect each command's result
~~~

All `WATCH`, `GET`, `MULTI`, and `EXEC` calls for one transaction must run on **the same Redis connection**, because watch state belongs to the connection. Never WATCH on connection A and EXEC on connection B.

`WATCH` **does not lock keys to stop other clients from writing**. It is **optimistic concurrency control**: other clients write normally; if a change happens, the committing transaction automatically aborts.

### 8.2. Two-Connection Experiment

Prepare on Client A:

~~~redis
SET app:lab:watch:balance 100
WATCH app:lab:watch:balance
GET app:lab:watch:balance
~~~

Client A reads 100. Before A calls `EXEC`, run on **Client B**:

~~~redis
SET app:lab:watch:balance 120
~~~

Return to Client A:

~~~redis
MULTI
SET app:lab:watch:balance 90
EXEC
~~~

`EXEC` returns **nil/null** because the watched key changed. The value 90 **was not written** by A's transaction. Reading the key again yields 120 (barring other writes).

If Client B did **not** intervene, `EXEC` can succeed; yet a succeeded transaction only guarantees no watched modification occurred in that window—it does not prove other business invariants hold.

### 8.3. WATCH and Key Expiration

Changes causing WATCH aborts can come from writes/deletes, **TTL expiration**, or eviction. In modern Redis (since Redis 6.0.9), a key expiring between `WATCH` and `EXEC` can also abort the transaction. Programs cannot assume "no client writes, so WATCH will always commit."

Points to remember:

- Call WATCH **before MULTI**, never queue WATCH inside MULTI.
- You can WATCH multiple keys, though watching more keys increases abort/retry likelihood.
- After `EXEC` or `UNWATCH`, WATCH state is cleared per Redis semantics.
- If the client decides not to transact (e.g., sold out), call `UNWATCH` or clean up the managed connection properly.
- When `EXEC` returns nil, **do not treat the transaction as succeeded**; retries must re-read fresh state.
- Avoid infinite retry loops under heavy contention; add backoff/jitter and cap attempts.

### 8.4. WATCH Does Not Solve Every Scenario

Suppose you only WATCH `remaining` while calling `SADD enrolled user42`. If `user42` is already in the Set, `SADD` returns 0; if code still decrements `remaining`, a seat is lost. The "user not yet enrolled" condition must also be checked, and consistency requires WATCHing all keys that can affect the decision—or moving to a server-side script.

If a transaction touches multiple keys in Redis Cluster, keys must obey same-hash-slot constraints. Never treat WATCH as a cross-shard distributed transaction.

## 9. Lua EVAL: Putting Check and Update into One Execution

When conditions must be verified **right next to writes**, Lua is a strong option. Redis provides commands such as `EVAL` and `EVALSHA` on scripting-enabled versions. A Lua script can:

1. Read remaining seats.
2. Check if the user is already enrolled.
3. Reject if sold out.
4. Decrement seats and add the user **in the same execution turn**.

### 9.1. Class Enrollment Script Example

Data:

~~~text
KEYS[1] = app:lab:class:{redis101}:remaining  (integer String)
KEYS[2] = app:lab:class:{redis101}:enrolled   (Redis Set)
ARGV[1] = userId to enroll
~~~

Script:

~~~lua
-- KEYS[1]: remaining
-- KEYS[2]: enrolled
-- ARGV[1]: stable user ID
local remainingKey = KEYS[1]
local enrolledKey = KEYS[2]
local userId = ARGV[1]

-- Check types before writing to avoid partial side effects from WRONGTYPE.
local balanceType = redis.call('TYPE', remainingKey).ok
local setType = redis.call('TYPE', enrolledKey).ok

if balanceType ~= 'string' then
  return redis.error_reply('remaining must be existing String')
end

if setType ~= 'none' and setType ~= 'set' then
  return redis.error_reply('enrolled must be Set or absent')
end

local remaining = tonumber(redis.call('GET', remainingKey))
if not remaining or remaining < 0 or remaining % 1 ~= 0 then
  return redis.error_reply('invalid remaining count')
end

if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
  return {0, remaining}  -- already enrolled, no write
end

if remaining <= 0 then
  return {1, remaining}  -- sold out, no write
end

redis.call('DECR', remainingKey)
redis.call('SADD', enrolledKey, userId)
return {2, remaining - 1} -- enrolled successfully
~~~

Return code convention:

| Code | Meaning | Any Write? |
|---:|---|---|
| 0 | User already enrolled | No |
| 1 | No seats left | No |
| 2 | Enrolled successfully | Decrements remaining and adds member |

While Redis executes the script, other clients' commands do not interleave **between steps** of the script. When two distinct users register concurrently at `remaining=1`, one succeeds and the other receives `sold out`.

**Data prerequisite:** `remaining` must already be validly initialized, and seats plus the Set must already be synchronized before running the script. This script does not automatically know `capacity` or mutation history in external systems.

### 9.2. Calling EVAL in redis-cli

For a short single-key script, test directly:

~~~redis
SET app:lab:lua:counter 0
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
GET app:lab:lua:counter
~~~

Here:

- First argument is the Lua code.
- `1` is the number of declared keys.
- `app:lab:lua:counter` is passed via `KEYS[1]`.

For multi-line enrollment scripts like Section 9.1, store the script in **managed application code or deployment config**, then invoke `EVAL` via your Java library rather than cramming long Lua into unreadable redis-cli one-liners.

### 9.3. KEYS and ARGV: Why Explicit Declaration Is Required

Redis requires scripts to declare **accessed keys** via the command's official key list. For `EVAL`, that is `numkeys` followed by `KEYS` arguments; non-key parameters go in `ARGV`.

Never dynamically concatenate strings inside Lua to access undeclared keys, especially in Redis Cluster. Explicit key declarations allow Redis to route commands, check permissions, and enforce hash-slot constraints properly.

`ARGV` represents untrusted input data. Validate IDs, integers, string lengths, access rights, and key names in the application layer, while verifying server-side preconditions as needed.

### 9.4. Lua Is Atomic, Not Rollback-Capable on Post-Write Errors

A running script can execute `SET` and then fail with `WRONGTYPE` on a later command. Redis **does not automatically undo** writes already performed.

Dangerous example:

~~~lua
redis.call('SET', KEYS[1], 'done')
redis.call('INCR', KEYS[2]) -- fails if key2 holds "hello"
return 'ok'
~~~

If `INCR` fails, `key1` has already been changed to `done`. That is why the script in Section 9.1 **checks types and preconditions before writing**.

Never interpret "atomic script" as "all writes roll back on error." Atomicity here means **no other commands interleave during execution**, not an undo log.

### 9.5. Long-Running Scripts Block Other Clients

Redis Lua scripts run in an execution model guaranteeing isolation from other Redis commands; a CPU-bound script or a loop over millions of members can occupy the server and raise p95/p99 latency for all affected requests.

Principles:

- Keep scripts **short**, with strictly bounded execution time.
- Never scan the entire keyspace or iterate huge Sets inside a slow script.
- Perform no arbitrary network I/O or external cross-system transactions.
- Use `SLOWLOG`, latency metrics, input limits, and code review.
- Once a script has written data, never assume it can always be safely aborted via `SCRIPT KILL`.

Scripts should handle only the invariant needing atomicity; slow tasks like sending emails, calling HTTP APIs, or building reports belong in separate services/queues.

### 9.6. EVALSHA and Script Caching

`EVALSHA` invokes a script already cached by the server by its SHA1 digest, avoiding resending the full script body each time. However, the script cache can be lost after restarts/failovers or flushed/evicted per version policy; clients must handle `NOSCRIPT` errors and reload the script or use compatible script-loading mechanisms.

Do not treat `EVALSHA` as a durable deployment artifact across all nodes. In Redis Cluster, scripts may need to be loaded/available on the executing node. Newer Redis versions also provide Redis Functions for more durable deployment as managed libraries.

## 10. Redis Functions: Server-Side Logic Deployed as Libraries

Redis 7 introduced **Redis Functions** with commands such as `FUNCTION LOAD`, `FUNCTION LIST`, and `FCALL`. They manage server-side logic as a deployed asset rather than relying solely on the ephemeral script cache.

Concept:

~~~text
Deployment:
  FUNCTION LOAD <function-library-code>

Application:
  FCALL register_user 2 remainingKey enrolledKey userId
~~~

This is **illustrative pseudocode**, not a runnable Function library verbatim. Function libraries must follow engine syntax and proper function registration; creating or updating libraries requires privileges and deployment workflows.

A minimal Lua function library to increment a counter:

~~~lua
#!lua name=lab_counters

redis.register_function('inc_one', function(keys, args)
  if #keys ~= 1 then
    return redis.error_reply('one key required')
  end
  return redis.call('INCR', keys[1])
end)
~~~

Once the library is loaded via an appropriate `FUNCTION LOAD` process:

~~~redis
SET app:lab:function:counter 0
FCALL inc_one 1 app:lab:function:counter
GET app:lab:function:counter
~~~

Redis Function structure and deployment permissions vary by version/distribution. Functions share the same atomic-execution isolation with other commands as server-side scripting; **they have no automatic rollback** for writes performed before an error.

### 10.1. EVAL or FCALL?

| Criterion | `EVAL`/`EVALSHA` | `FCALL` / Redis Functions |
|---|---|---|
| Logic source | Script sent by client or invoked from cache | Function inside a library deployed on Redis |
| Lifecycle | Script cache requires handling `NOSCRIPT`/reloading | Libraries managed via FUNCTION commands and corresponding persistence |
| Invocation | `EVAL` code or `EVALSHA` digest | `FCALL` function-name |
| Prerequisites | Scripting-enabled server, ACL permissions | Redis 7+ or compatible version with Functions, ACL permissions |
| Conditional read/write | Yes | Yes |
| Key limitations | Atomic execution, **no rollback**, avoid slow scripts | Similar, plus requires deployment/versioning discipline |

**Never issue `FUNCTION LOAD` in production without authorization/approval**; this modifies server logic, unlike merely calling an already-deployed function. Require code review, versioning, canarying, and functional rollback plans.

## 11. Comparison by Business Scenario

| Requirement | Mechanism to Consider First | Why |
|---|---|---|
| Increment a request counter | `INCR` | Atomic primitive, single round trip |
| Set TTL if key does not exist | `SET NX EX` | One command handles condition and expiration |
| Read scores for 500 users across independent keys | Pipeline / batch | Cuts round trips, no transaction needed |
| Update two keys without exposing intermediate state between Redis commands | `MULTI/EXEC` | Group execution without interleaving |
| Read first, then update if version unchanged | `WATCH` + `MULTI/EXEC` | Optimistic CAS with retry |
| Check seats, prevent duplicates, and decrement seat count | Lua/Function | Read–branch–write in one server-side call |
| Count unique IDs using a Set | `SADD`/`SCARD` | Prevents duplicates automatically |
| Update multiple fields of the same Hash | `HSET key field value ...` | One Hash command for multiple fields |
| Send email and write Redis in one transaction | No Redis mechanism suffices alone | Needs outbox/idempotency and transactional source |
| Transfer money across two different sources of truth | Never MULTI/Lua alone | Requires proper transactions, durability, and reconciliation |

### 11.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["What Redis operation is needed?"] --> B{"Does one command already express the invariant?"}
    B -- "Yes" --> C["Prefer single command: INCR, SADD, SET NX EX..."]
    B -- "No" --> D{"Only want to cut round trips?"}
    D -- "Yes" --> E["Pipeline/batch independent commands"]
    D -- "No" --> F{"Can write commands be fixed in advance?"}
    F -- "Yes" --> G{"Need read-check-write under contention?"}
    G -- "No" --> H["MULTI/EXEC"]
    G -- "Yes" --> I["WATCH + MULTI/EXEC + retry"]
    F -- "No, must branch on fresh data" --> J["Lua EVAL or Redis Function"]
    H --> K["Check runtime errors and invariants"]
    I --> K
    J --> K
~~~

This flowchart is a technical guide, not a substitute for evaluating durability, clustering, permissions, and non-Redis business requirements.

## 12. Redis Cluster: Hash Slot Limits and Atomicity

In Redis Cluster, each key belongs to one hash slot. Multi-key operations needing simultaneous execution generally require placing keys in **the same slot** so Redis can run transactions or scripts under its supported model.

Example:

~~~text
app:lab:class:{redis101}:remaining
app:lab:class:{redis101}:enrolled
                ^------^
              same hash tag
~~~

Both keys share the hash tag `{redis101}`, so they map to the same hash slot. You can verify in a Cluster environment:

~~~redis
CLUSTER KEYSLOT app:lab:class:{redis101}:remaining
CLUSTER KEYSLOT app:lab:class:{redis101}:enrolled
~~~

Both must return the same slot to use a multi-key script on one node as designed above.

Key points:

- `MULTI/EXEC` does not automatically become a distributed transaction across keys on multiple shards.
- Multi-key `EVAL`/`FCALL` cannot be assumed atomic across independent nodes/slots.
- `WATCH` across keys spread over multiple slots is not a cluster-wide conflict detector.
- Pipelining can send commands to multiple shards via a cluster client, yet still **does not create a distributed transaction**.
- The Redis client must support Cluster, route commands to the right node, and handle `MOVED`/`ASK` per topology.

Never put **all** keys across the entire system under one hash tag just to avoid `CROSSSLOT`; that creates hotspots and defeats load distribution. Choose an aggregate boundary that genuinely needs atomicity, such as one class, one order, or one account.

### 12.1. Transferring Between Two Accounts on Different Slots

Suppose Account A and Account B reside in different slots. A Lua script running on one node cannot guarantee debiting A and crediting B as a cross-shard atomic transaction.

Choose one of these appropriate patterns:

- Colocate data requiring atomicity in the same slot if scale and load distribution permit.
- Use a transactional data store as the authoritative system of record.
- Design a multi-step workflow with idempotency, compensating actions, reconciliation, and explicit intermediate states.
- Never advertise pipelining or separate per-shard MULTI calls as a cross-slot transaction.

## 13. TTL, Network Errors, and Retries in Concurrent Operations

### 13.1. TTL Can Affect WATCH Outcomes

A watched key can expire before `EXEC`. In modern Redis, expiration is treated as a modification that can abort the transaction. Retry logic must account for keys disappearing upon re-read; never default missing keys to 0 in business logic if absence means "uninitialized."

### 13.2. Lost Replies Do Not Mean Unexecuted Operations

Timeline:

~~~text
Client sends EVAL or EXEC
Redis executes and updates keys
Network connection drops
Client receives no reply
~~~

The client cannot know whether the operation committed. Blindly retrying `INCR`, `DECR`, or a seat-decrement script **can repeat the effect**, unless the operation is made idempotent via a request/event ID.

Options:

- Attach a **requestId** and store processed state within the same atomicity boundary.
- Read/check actual state under explicit conditions before retrying.
- With message brokers/databases, use inbox/outbox and unique constraints to prevent duplicates at the authoritative source.
- Size idempotency record TTLs to cover the full retry window.
- Never equate `EXEC=success` with "durable across all replicas."

### 13.3. Durability and Replication

Commands like `WAIT` help wait for a level of replication acknowledgment; waiting on AOF fsync can depend on version/configuration, such as `WAITAOF` in supported versions. Still, replica acknowledgments **do not automatically make transactions absolutely durable across every crash/failover scenario**.

Define RPO/RTO, persistence policies, replication topology, snapshots/backups, and reconciliation mechanisms. For payments, audits, or strict seat counts, consider an appropriate transactional data store rather than relying solely on a Redis script.


## 14. Java/Jedis: Choosing the Right API for the Goal

Examples use a learning Redis instance at `127.0.0.1:6379`. In production, use connection pooling, timeouts, ACL/TLS, exception handling, and Cluster-aware clients where required. Class/method names can vary across Jedis versions; check the actual API of your dependency.

### 14.1. Single Command: Incrementing a Counter

~~~java
import redis.clients.jedis.Jedis;

public class AtomicCounterDemo {
    public static void main(String[] args) {
        String key = "app:lab:java:atomic-counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, "0");

            long first = jedis.incr(key);
            long second = jedis.incr(key);

            System.out.println(first);  // 1
            System.out.println(second); // 2

            jedis.del(key);
        }
    }
}
~~~

Use `INCR` to avoid the `GET→SET` race. However, if the client misses the `INCR` reply due to timeout, never auto-retry if the business event must count exactly once.

### 14.2. Pipeline: Two Independent Commands

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public class PipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String keyA = "app:lab:java:pipeline:a";
            String keyB = "app:lab:java:pipeline:b";

            jedis.set(keyA, "0");
            jedis.set(keyB, "hello");

            Pipeline pipeline = jedis.pipelined();
            Response<Long> count = pipeline.incr(keyA);
            Response<String> value = pipeline.get(keyB);

            pipeline.sync(); // send/receive queued commands and replies

            System.out.println(count.get()); // 1
            System.out.println(value.get()); // "hello"

            jedis.del(keyA, keyB);
        }
    }
}
~~~

Before `sync()`, `Response<T>` instances are **unresolved futures**; never call `get()` early to drive logic depending on unreceived results. This pipeline does not create a transaction over `keyA`/`keyB`.

### 14.3. MULTI/EXEC: Non-Interleaved Command Group

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Transaction;

public class TransactionDemo {
    public static void main(String[] args) {
        String key = "app:lab:java:tx-counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, "0");

            Transaction tx = jedis.multi();
            tx.incr(key);
            tx.incr(key);
            tx.get(key);

            List<Object> results = tx.exec();

            System.out.println(results); // logically: [1, 2, "2"]
            jedis.del(key);
        }
    }
}
~~~

`exec()` returns results in command order; individual elements may be execution errors. Even when `EXEC` succeeds at the protocol level, inspect errors **per command** before reporting business completion.

### 14.4. WATCH: Bounded Enrollment and Duplicate Prevention

The snippet below shows an optimistic transaction with **two keys sharing a slot if running on Redis Cluster**. Assume `remaining` is initialized to a non-negative integer, and `enrolled` is a Set or absent.

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Transaction;

public final class WatchEnrollmentDemo {
    private static final String REMAINING =
        "app:lab:class:{redis101}:remaining";
    private static final String ENROLLED =
        "app:lab:class:{redis101}:enrolled";

    public enum Outcome {
        ADDED, ALREADY_ENROLLED, SOLD_OUT, CONFLICT
    }

    public static Outcome enroll(Jedis jedis, String userId) {
        for (int attempt = 0; attempt < 5; attempt++) {
            jedis.watch(REMAINING, ENROLLED);

            String raw = jedis.get(REMAINING);
            if (raw == null) {
                jedis.unwatch();
                throw new IllegalStateException("Class not initialized");
            }

            long remaining = Long.parseLong(raw);
            if (jedis.sismember(ENROLLED, userId)) {
                jedis.unwatch();
                return Outcome.ALREADY_ENROLLED;
            }
            if (remaining <= 0) {
                jedis.unwatch();
                return Outcome.SOLD_OUT;
            }

            Transaction tx = jedis.multi();
            tx.decr(REMAINING);
            tx.sadd(ENROLLED, userId);
            List<Object> result = tx.exec();

            if (result == null) {
                // Write/delete/expire occurred on a WATCHed key: retry from start.
                continue;
            }

            // Production: inspect per-element EXEC errors and invariants.
            return Outcome.ADDED;
        }

        return Outcome.CONFLICT;
    }
}
~~~

This code demonstrates the **`WATCH`–read–check–`MULTI`–`EXEC` protocol**. A production implementation must validate `userId`, data types, `remaining` validity, runtime errors in `EXEC`, connection failures, retry policies, and `Long.parseLong` exceptions.

If an error/exception occurs between `WATCH` and `EXEC`, clean up WATCH state before reusing the connection, or close/discard it. Never share one `Jedis` connection concurrently across threads: transaction/WATCH state is **per-connection**.

### 14.5. Lua Script: Server-Side Conditions

To run Lua from Java, Jedis's `eval` accepts a key list and an argument list. Example short script that decrements only if the current value exceeds 0:

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;

public class ConditionalDecrementDemo {
    private static final String KEY = "app:lab:java:stock";

    private static final String LUA =
        "local raw = redis.call('GET', KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local count = tonumber(raw); " +
        "if not count then return redis.error_reply('bad count') end; " +
        "if count <= 0 then return 0 end; " +
        "redis.call('DECR', KEYS[1]); " +
        "return 1";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(KEY, "1");

            Object first = jedis.eval(LUA, List.of(KEY), List.of());
            Object second = jedis.eval(LUA, List.of(KEY), List.of());

            System.out.println(first);  // 1, decremented
            System.out.println(second); // 0, exhausted
            System.out.println(jedis.get(KEY)); // "0"

            jedis.del(KEY);
        }
    }
}
~~~

In real applications, if multiple keys or `requestId` idempotency are needed, design a more thorough script with matching hash slots and precondition validation **before writes**. Never put entire application workflows, HTTP calls, or unbounded loops inside Redis scripts.

### 14.6. Transactions and Pipelining Are Not Mutually Exclusive

A Java client can pipeline transaction commands to reduce round trips, while still parsing `QUEUED` replies and the `EXEC` array accurately. **Wrapping a transaction in a pipeline does not change `MULTI/EXEC` properties**: still no runtime rollback, still no server-side `if` branching.

## 15. Measuring Performance and Mechanism Selection Criteria

### 15.1. Measure Along with the Invariant, Not Just One Command

For example, a class-enrollment benchmark must check **correctness** after running 1,000 concurrent requests:

~~~text
capacity = 100
successfulUniqueEnrollments = 100
remaining = 0
SCARD enrolled = 100
no user enrolled twice
no negative counts or half-finished writes
~~~

If an approach achieves ultra-low latency yet leaves `remaining=-5`, that approach is **wrong**, not optimal.

Benchmark against test data—never generate load on production Redis. Test multi-client contention, connection drops, timeouts, retries, and eviction/TTL under controlled conditions.

### 15.2. Metrics to Observe

| Metric | Why It Matters |
|---|---|
| p50/p95/p99 request latency | User-facing latency, especially tail latency |
| Round trips/operation | Pipelining/scripts can cut network waits |
| Redis command execution time | Distinguishes Redis CPU from client RTT |
| Throughput/QPS | Efficiency under increasing load |
| Transaction abort rate | How often `WATCH` detects contention |
| Retry rate and retry success | Guards against retry storms on hot keys |
| Lua/Function runtime | Slow scripts can block other clients |
| Memory/response queue | Large pipelines can spike memory usage |
| Error rates by type | WRONGTYPE, EXECABORT, NOSCRIPT, CROSSSLOT, NOPERM |
| Invariant violations | Strongest evidence of correctness |
| Failover/RPO/RTO | Quantifies data-loss risk during outages |

### 15.3. Common Redis Diagnostic Tools

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
LATENCY LATEST
CLIENT LIST
~~~

`INFO`, `SLOWLOG`, `LATENCY`, and `CLIENT LIST` may be restricted by ACLs. `SLOWLOG` records **Redis server execution time** exceeding the threshold, excluding network/connection-pool time. `LATENCY LATEST` relies on configured latency monitoring.

Never run `MONITOR` for extended periods on high-traffic or sensitive environments; it incurs high overhead and exposes commands/values to observers' logs.

### 15.4. Recommended Order of Optimization Choices

1. Look for a **single-command** primitive instead of GET–SET or check-then-add.
2. For multiple independent operations, use **pipelining/batching** with bounded sizes.
3. For fixed-sequence group execution, use `MULTI/EXEC` and check runtime errors.
4. For client-side version checks, use `WATCH` with bounded retries.
5. For multi-key server-side branching/conditions, use short Lua/Functions with error tests.
6. Increase complexity only after measuring correctness, contention, latency, and cluster limits.

## 16. Security and Safe Operations

Never accept arbitrary key names from users and pass them directly into `EVAL`. Verify ownership, tenant, and key patterns. Use ACLs to restrict commands; calling `EVAL`/`FCALL` may be restricted by policy, and admin credentials should never serve everyday requests.

In Redis Cluster, verify passed keys match the slot contract. Never enable or load new Redis Functions in production outside change management.

Tokens, PII, or payment details may appear in script/transaction arguments and logs. Never record raw sensitive values in SLOWLOG, telemetry, or error reports if avoidable.

Never write scripts with unbounded loops, million-key scans, or deliberate Redis blocking; a slow script impacts every workload sharing the instance. Enforce request size limits, key counts, timeouts, permissions, and code reviews.

## 17. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Counter misses increments | Java `GET → SET` lost update | Use `INCR`/`INCRBY` |
| Pipeline runs fast but stock goes negative | Pipelining does not check conditions atomically | Use Lua/Function or WATCH |
| `EXEC` returns list with an error | One command failed at runtime while other writes ran | Validate preconditions; inspect each item; reconcile |
| `EXECABORT` | Error while queuing inside MULTI | Fix syntax/commands before retrying |
| `EXEC` returns nil | WATCH saw key modified or expired | Bounded retry, re-read from start |
| Frequent WATCH aborts | Hot key / contended workload | Shrink WATCH window, use script if appropriate |
| Lua errors yet key changed | Script did not roll back pre-error writes | Validate before writes; design compensation |
| `NOSCRIPT` | Script cache missing or not loaded on node | Reload script or use supported deployment flow |
| `CROSSSLOT` | Transaction/script touches multiple slots | Choose hash tag matching the aggregate |
| Mis-parsed pipelined replies | Each command has a reply; EXEC returns an array | Parse strictly by order and type |
| Pooled connection returned in MULTI/WATCH | Incomplete connection cleanup | End transaction/unwatch; close broken connections |
| Request timed out yet counter incremented twice | Retry after ambiguous outcome | Idempotency ID; avoid blind retries |
| Sudden Redis latency spike | Long Lua script or huge pipeline batch | Bound task size; measure p99 and memory |
| Failover loses updates | Persistence/replication below SLA | Design RPO, backups, acknowledgments, reconciliation |
| Duplicate user registered yet seats decreased | Decremented `remaining` despite `SADD` returning 0 | Check membership inside the same execution |
| Job lock deleted by mistake | `DEL` lease without verifying owner | Compare owner token in script for safe delete |

## 18. Practice Labs

**Environment:** learning Redis instance, prefix `app:lab:`. Never wipe databases or run benchmarks on shared production instances.

### Exercise 1 — Counter: GET/SET vs. INCR

Create `counter=0` and two clients; both read the same value and then both write the incremented number. Observe the potential lost update. Then have both clients call `INCR` once each.

**Task:** explain why `INCR` is atomic, yet retrying after a network timeout still needs idempotency if the counter represents a business event.

### Exercise 2 — Pipeline: Cutting RTT Without Atomicity

Using Jedis `PipelineDemo`, increment three counters and read three keys via a pipeline. Compare sequential vs. pipelined latency under identical network/RPS conditions.

**Task:** give an example of what happens to other commands if one command in the pipeline raises `WRONGTYPE`. Why is `GET–DECR–SADD` in one pipeline still unsafe for capacity?

### Exercise 3 — MULTI/EXEC and Runtime Errors

~~~redis
SET app:lab:exercise:bad hello
DEL app:lab:exercise:ok
MULTI
SET app:lab:exercise:ok yes
INCR app:lab:exercise:bad
GET app:lab:exercise:ok
EXEC
GET app:lab:exercise:ok
~~~

**Task:** explain why `GET app:lab:exercise:ok` still returns `yes` despite `INCR` failing inside the transaction. Contrast with a syntax error causing `EXECABORT` before execution.

### Exercise 4 — WATCH Aborts Under Concurrent Writes

Client A calls `WATCH key` and `GET`; Client B modifies the key; Client A calls `MULTI/SET/EXEC`. Observe `EXEC` returning nil, then retry when B stops writing.

**Task:** distinguish WATCH from a lock, explain why retries must re-read state, and explain why TTL expiration must also be handled.

### Exercise 5 — Lua Decrementing Seats

Use `ConditionalDecrementDemo` to ensure stock never drops below 0. Start at 1 and invoke twice. Then extend the script to manage the `enrolled` Set and skip decrementing if the user is already enrolled.

**Task:** identify which type checks must run before writing; test a runtime error inside the script and explain why there is no rollback.

### Exercise 6 — Same-Slot Keys on Redis Cluster

Design two keys for class `redis101` sharing hash tag `{redis101}`; check `CLUSTER KEYSLOT`. Compare against two keys with different tags.

**Task:** explain why cross-slot multi-key MULTI/EVAL does not magically become a distributed transaction. State the hotspot risk if all classes share one hash tag.

### Exercise 7 — Retrying After Disconnect

Suppose `EVAL` succeeded on Redis, but the client lost the reply. Design an idempotency key based on `requestId` so seats are never decremented twice.

**Task:** specify requestId retention duration, retry handling, the meaning of an unknown outcome, and reconciliation if the client crashes.

### Exercise 8 — Benchmark and Invariant Verification

With `capacity=100`, simulate 500 requests containing duplicate and distinct IDs. Compare read-check-write, WATCH/MULTI, and Lua implementations.

**Task:** measure successful requests, unique users, remaining count, WATCH abort count, p95/p99, CPU, and latency. **PASS criteria:** non-negative, no duplicate enrollments, no seat-count drift.

### Exercise 9 — When Not to Use a Redis Transaction

A request writes an order to a database, deducts inventory, and sends an email. Explain why pipelining, MULTI/EXEC, or Lua in Redis does not create a transaction spanning all those systems.

**Task:** sketch an outbox, idempotency, and retry/compensation workflow; state the authoritative data store used for reconciliation.

## 19. Self-Check Questions

1. In what sense does Redis process an `INCR` command atomically?
2. Why can `GET → compute in Java → SET` suffer lost updates?
3. What problem does pipelining solve? Does it guarantee no other commands interleave in the batch?
4. Does `MULTI` execute queued commands immediately or wait for `EXEC`?
5. Can you use a `GET` result inside MULTI to branch in Java before EXEC?
6. How does `EXEC` guarantee isolation?
7. Does a runtime error in one `EXEC` command roll back earlier writes?
8. How does `DISCARD` differ from a post-EXEC rollback?
9. Does `WATCH` lock keys or detect changes to abort?
10. When `WATCH` detects a change, what does `EXEC` return and what should the application do?
11. Why doesn't WATCHing the same key on two separate connections form a complete client transaction?
12. Which command should you use if you only need to increment a counter or add a unique member?
13. When is Lua/Function better than WATCH/MULTI?
14. Can a Lua script read and branch on freshly read values?
15. Why doesn't "atomic Lua" mean rollback when a script errors?
16. Under what conditions can `EVALSHA` encounter `NOSCRIPT`?
17. How do Redis Functions differ from `EVAL` in logic lifecycle management?
18. How does Redis Cluster constrain multi-key transactions and scripts?
19. Why doesn't a timeout prove Redis did not execute the request?
20. Why doesn't retrying `INCR` guarantee exactly-once?
21. When are pipelining and transactions combined?
22. Which metrics matter when measuring contention, especially WATCH abort rate?
23. Why can a script iterating over a million members slow down other clients?
24. Why doesn't a Redis transaction create a transaction with external email or database systems?
25. With `capacity=100`, which invariants must be verified after a concurrency test?

## 20. Summary of Design Principles

| If your need is… | Reach first for |
|---|---|
| One update already served by an atomic primitive | **Single command** (`INCR`, `SADD`, `SET NX EX`...) |
| Many independent requests needing fewer round trips | **Pipeline**, with bounded batch sizes |
| Ordered group of commands without interleaving at execution | **MULTI/EXEC**, checking per-command errors |
| Optimistic read–check–write based on current version/key | **WATCH + MULTI/EXEC**, bounded retries |
| Branching on Redis state then updating same-slot keys | Short **Lua EVAL / Redis Function**, validate before write |
| Transactions spanning Redis and DB/email or multiple shards | **Proper transaction/compensation design**, not just these primitives |

**Key takeaway:** **single commands** solve atomicity for one primitive, **pipelining** reduces round trips without creating a transaction, **MULTI/EXEC** isolates a sequence of commands at execution without rolling back runtime errors, and **Lua/Redis Functions** enable atomic conditional logic inside Redis yet still do not roll back pre-error writes. `WATCH` adds optimistic concurrency, not an exclusive lock. To keep systems correct under contention, protect invariants, place related keys in the same slot when required, control retries/idempotency, TTLs, ACL permissions, and durability. Lower latency only has value when business outcomes remain accurate.
