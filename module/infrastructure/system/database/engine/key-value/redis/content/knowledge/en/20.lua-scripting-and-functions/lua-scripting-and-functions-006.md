# Time Limits, Script Errors, and SCRIPT KILL in Redis

> **Chapter:** Lua and Functions  
> **Topic:** Execution time limits for Lua/Redis Functions, the `BUSY` state, stopping mechanisms via `SCRIPT KILL` or `FUNCTION KILL`, runtime errors and atomicity, preventing long-running scripts, incident observability, and Java Jedis integration.  
> **Context:** The `DATABASE_ENGINE_KEY_VALUE_REDIS` module covers Redis as a key–value store with Strings, Hashes, Sets, Sorted Sets, Streams, TTL, replication, clustering, Java clients, and performance diagnostics. This lesson clarifies the limits of placing multi-command logic inside a server-side Redis script.

Redis Lua scripting lets you send a program snippet to the server via `EVAL`/`EVALSHA` or deploy Redis Functions and invoke them with `FCALL`. Read, conditional-check, and write steps can thus execute as **one unit without commands from other clients interleaving**. This is very useful for quotas, stock reservations, conditional counters, and race conditions that separate `GET → SET` sequences cannot solve.

Yet that same strength introduces a hazard: **while a script is running, Redis does not process normal commands from other clients**. If a script accidentally runs millions of iterations, scans a huge collection, or lacks a stopping condition, the entire Redis instance suffers. Once a warning threshold is exceeded, Redis returns `BUSY` to other connections, **but does not automatically terminate the script**. A script that has already written data also **cannot be safely stopped by `SCRIPT KILL`**.

This is a lesson on **correctness and incident handling**, not a guide to hanging servers. The practice exercises at the end **do not create infinite loops, run long scripts, alter global configuration, or execute `SHUTDOWN NOSAVE`**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain that Redis scripting/Functions run atomically in the sense of **isolation**, yet **do not auto-rollback** if a script writes data and then errors.
2. Understand `busy-reply-threshold` (default ~5,000 ms) and the meaning of `BUSY` errors.
3. Distinguish **Java-side timeouts**, **Redis busy threshold**, and **actual script execution time**.
4. Determine when `SCRIPT KILL` succeeds versus when it returns `NOTBUSY` or `UNKILLABLE`.
5. Distinguish `SCRIPT KILL` for `EVAL`/`EVALSHA` from `FUNCTION KILL` for `FCALL` (Redis 7.0+).
6. Explain the differences between `redis.call`, `redis.pcall`, compile errors, and runtime errors.
7. Design scripts with input bounds, thorough pre-write validation, and predictable compute costs.
8. Build a runbook for responding to Redis `BUSY` without accidentally losing data.
9. Apply `KEYS`/`ARGV`, Redis Cluster same-slot rules, ACLs, persistence, and monitoring.
10. Write Java Jedis code with timeouts, error classification, and idempotency for unknown outcomes.

## 2. Where Do Lua Scripts Run and Why Can They Block Redis?

Redis executes scripts inside the server where Redis commands execute. A single `EVAL` can issue multiple commands via `redis.call`:

```lua
local value = redis.call('GET', KEYS[1])
if not value then
    return 0
end
return tonumber(value)
```

From the client's perspective, that is **one `EVAL` command**, yet internally it may perform many reads and writes.

### 2.1. Atomicity as Non-Interleaving

For example, client A runs:

```text
EVAL:
    GET stock
    if stock >= qty then
        DECRBY stock qty
        INCRBY reserved qty
    end
```

While script A runs, client B cannot run a normal Redis command between `DECRBY` and `INCRBY`. Thus scripts eliminate race conditions between the two updates when **all relevant conditions and mutations live inside the script**.

### 2.2. The Flip Side: Every Other Client Must Wait

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: EVAL long script
    Note over R: Executes Lua; does not process normal commands
    B->>R: GET session
    Note over B,R: GET must wait
    Note over R: busy-reply-threshold exceeded
    R-->>B: BUSY (instead of GET result)
    Note over R: Script is still running
    R-->>A: EVAL result or error when script finishes
```

Therefore, "pushing all processing into Lua" is not an unlimited throughput trick. **Short, bounded scripts** are helpful; **long loops, heavy computation, or unbounded scans** are severe availability risks.

## 3. Three Types of "Timeouts" Not to Confuse

| Mechanism | Where detected | Consequence | Stops server script? |
| --- | --- | --- | --- |
| Command/socket timeout in Jedis | Java client | Client may drop connection or report timeout | **Not by default** |
| `busy-reply-threshold` | Redis server | Logs warning and returns `BUSY` to most other commands once exceeded | **No** |
| `SCRIPT KILL`/`FUNCTION KILL` | Redis server via admin command | Attempts to stop running script/function if **no writes yet** | **Conditionally** |
| `SHUTDOWN NOSAVE` | Redis server | Stops server without normal snapshot save | Stops entire Redis; very dangerous |

**It does not mean** a 5-second threshold guarantees any `EVAL` finishes within 5 seconds. The threshold is a mechanism to **detect and allow handling a busy condition**, not an auto-rollback timer.

### 3.1. Example of a Client Timeout with Unknown Outcome

```text
T = 0 ms: Java sends stock-reservation EVAL.
T = 900 ms: Redis finishes writing stock.
T = 1000 ms: Client drops connection / times out before reading reply.
T = 1200 ms: Application plans to retry.
```

The application cannot deduce from a timeout that "Redis did nothing." If the script already succeeded, retrying without idempotency can reserve inventory **a second time**.

In that case, the error category should be **`EXECUTION_OUTCOME_UNKNOWN`**, not automatically treated as a business conflict.

## 4. Configuring busy-reply-threshold and Historical Naming

Current Redis uses the configuration parameter:

```redis
CONFIG GET busy-reply-threshold
```

The standard default in Redis documentation is **5,000 milliseconds (5 seconds)**.

Older docs may refer to `lua-time-limit`; in operations, check **the configuration name supported by your exact running Redis version/edition**. On some managed Redis offerings, `CONFIG GET` or `CONFIG SET` is restricted by policy—application users should not be granted admin privileges just to inspect timeouts.

### 4.1. What Happens When the Threshold Is Exceeded?

When a script runs longer than the threshold:

1. Redis logs a slow-script warning.
2. Redis switches to accepting only limited emergency control commands.
3. Most other Redis commands, including routine reads, receive `BUSY`.
4. The running script **keeps running**; it is not auto-killed.
5. Once the script finishes normally, Redis exits the busy state and resumes normal command handling.

A typical message:

```text
BUSY Redis is busy running a script.
You can only call SCRIPT KILL or SHUTDOWN NOSAVE.
```

For Redis Functions, the message may mention `FUNCTION KILL` instead of `SCRIPT KILL`.

### 4.2. Raising the Threshold Does Not Fix a Hung Script

Raising the threshold from 5,000 to 60,000 ms only forces clients to wait longer before seeing `BUSY`. It does not eliminate infinite loops or lower CPU cost.

Lowering the threshold does not make Redis force-terminate scripts either; it only changes when Redis reports the slow-script state. Fix work bounds, partitioning, and execution time **in the script design** before considering configuration changes.

**Do not run `CONFIG SET` in lab exercises**: it mutates the entire Redis instance and requires explicit admin policy.

## 5. SCRIPT KILL: Syntax and Scope

Syntax:

```redis
SCRIPT KILL
```

This is a control command for a currently executing Lua script started via `EVAL`, `EVALSHA`, or supported variants. It takes no SHA, script ID, or key name argument.

Available since Redis 2.6, `SCRIPT KILL` stops a long-running script under allowed conditions **when it has not executed any data writes**.

### 5.1. Why Stop Only Before the Script Writes?

A script might have run:

```lua
redis.call('SET', KEYS[1], 'reserved')
-- Then accidentally entered a very long task.
```

If Redis aborted it immediately, other clients would see only **partial** writes of a multi-step operation. Redis protects its non-interleaving contract by **refusing safe kill once writes have occurred**.

Hence:

- Script **has not written**: can usually be stopped with `SCRIPT KILL` while killable.
- Script has executed **a write operation**: `SCRIPT KILL` refuses.
- Script called via read-only `EVAL_RO` on supported versions: if truly read-only, it cannot write, making safe kill much clearer.
- Stopping Redis via `SHUTDOWN NOSAVE` is a completely different emergency measure, **not a way to roll back a script**.

### 5.2. SCRIPT KILL Cannot Target an Arbitrary Client

Redis executes one running script at a time on a given node. `SCRIPT KILL` acts on **the script currently executing on the connected node**, with no arguments to specify "kill script by orderId" or "kill tenant X's script."

In Redis Cluster, you must target **the exact busy node/shard**; sending `SCRIPT KILL` to a different node returns `NOTBUSY` even while another shard is stuck.

## 6. SCRIPT KILL Outcomes: OK, NOTBUSY, and UNKILLABLE

| Result | Meaning | Recommended action |
| --- | --- | --- |
| `OK` | Stopped the running script eligible for termination | Reconcile the failed request; fix script before re-running |
| `NOTBUSY` | No script/function is currently running on that node | Verify node, timing, and state; script may have already finished |
| `UNKILLABLE` | Script already wrote data, or replication state prevents safe stop | Do not loop kill forever; follow admin runbook |
| `NOPERM` | Account lacks permission for the command | Escalate to an authorized operator; do not grant broad perms casually |
| Connection error/timeout | Unknown whether command was processed | Check Redis health/logs safely |

### 6.1. NOTBUSY Does Not Mean "Nothing Went Wrong"

A slow script may have just finished right before an operator issued `SCRIPT KILL`:

```text
08:00:00  EVAL starts
08:00:05  Redis enters BUSY state
08:00:07  EVAL finishes normally
08:00:08  Operator sends SCRIPT KILL → NOTBUSY
```

`NOTBUSY` only tells you **no script was running at the instant the command reached that node**. It does not prove the earlier request succeeded cleanly, wrote nothing, or caused no latency impact.

### 6.2. UNKILLABLE Is a High-Severity Escalation Signal

Typical message:

```text
UNKILLABLE Sorry the script already executed write commands
against the dataset. You can either wait the script termination
or kill the server in a hard way using the SHUTDOWN NOSAVE command.
```

Treat this as **a high-severity incident alert**, not an instruction to automatically run `SHUTDOWN NOSAVE`. An abrupt process stop can lose unpersisted writes, and recovery/replication behavior depends on configuration and topology. Stopping the server requires operational authority and assessment of data loss, HA/failover, and backup state.

On a replica, a script executing in the replication stream from a primary may also be unkillable; inspect logs and role/replication status rather than assuming every `UNKILLABLE` was caused by local writes.

## 7. When Is FUNCTION KILL Needed Instead of SCRIPT KILL?

Redis 7.0 introduced **Redis Functions**: code loaded as server libraries and called via `FCALL` or `FCALL_RO`.

| Execution API | Invocation command | Stop command |
| --- | --- | --- |
| Eval script | `EVAL`, `EVALSHA` | `SCRIPT KILL` |
| Read-only eval script | `EVAL_RO`, `EVALSHA_RO` | `SCRIPT KILL` |
| Redis Function | `FCALL` | `FUNCTION KILL` |
| Read-only Redis Function | `FCALL_RO` | `FUNCTION KILL` |

Syntax:

```redis
FUNCTION KILL
```

Like `SCRIPT KILL`, it can stop a running function **only if no data writes have occurred**, preserving isolation. A long function can trigger `BUSY`, and `FUNCTION KILL` is the corresponding control command.

To inspect function info once Redis resumes serving normal commands:

```redis
FUNCTION STATS
FUNCTION LIST
```

`FUNCTION STATS` can display the active function and elapsed duration depending on state and version. While the node is still `BUSY`, normal inspection commands may also be rejected; **do not count on running `FUNCTION STATS` during a lockup**.

### 7.1. Functions Are Managed Differently from Script Cache

`EVAL`/`EVALSHA` use the SHA script cache, requiring apps to handle `NOSCRIPT` after restarts/failovers/flushes (and Redis 7.4+ adds eviction for `EVAL`-loaded scripts). Redis Functions are managed by library with a separate lifecycle and persistence; never run `SCRIPT FLUSH` to stop an active `FCALL`.

**Distinction:** `SCRIPT FLUSH` clears the script cache, while `FUNCTION FLUSH` clears function libraries; **neither replaces `SCRIPT KILL` or `FUNCTION KILL` during a `BUSY` incident**, and both can break live applications.

## 8. Lua Errors: Compile Errors, Runtime Errors, and Redis Command Errors

Not every error from `EVAL` leaves the same effect on data.

| Category | Example | Might data already be modified? |
| --- | --- | --- |
| Lua syntax error before execution | Missing `end`, invalid Lua syntax | Script body never ran |
| Redis command error before writes | `GET` on wrong key type | Usually no writes if no earlier write step |
| Error after prior write commands | `SET` succeeded then `INCR` hit wrong type | **Yes**, earlier writes remain |
| `redis.pcall` catches error | Command errored yet script kept deciding | Writes could happen before or after the error |
| Script exceeded `BUSY` threshold | Still running | Cannot assume nothing was written |
| `SCRIPT KILL` succeeded | Script had not written before stopping | No writes from the killed script |
| Timeout in Java | Client received no reply | **Impossible to know** without checking state |

### 8.1. redis.call and redis.pcall

Two Lua APIs for calling Redis commands:

```lua
local value = redis.call('GET', KEYS[1])
```

`redis.call` returns the reply on success; if the Redis command hits a runtime error, it causes **the script to raise an error** back to the client (unless Lua catches it via a suitable mechanism).

```lua
local reply = redis.pcall('INCR', KEYS[1])
if type(reply) == 'table' and reply.err then
    return redis.error_reply('ERR invalid counter')
end
return reply
```

`redis.pcall` returns an **error reply object** for the script to handle instead of throwing immediately like `redis.call`. **Catching an error does not undo** writes executed earlier.

### 8.2. Scripts Provide Isolated Atomicity, Not SQL-Style Rollback

This distinction is vital:

```lua
redis.call('SET', KEYS[1], 'done')       -- Write already succeeded.
redis.call('INCR', KEYS[2])             -- May fail if key is not an integer.
return 1
```

If `INCR` fails, the client sees an `EVAL` error, yet `KEYS[1]` **still holds `done`**. Redis does not automatically roll back `SET` just because the script exited with an error.

**Conclusion:** `EVAL` is atomic in the sense of **no interleaving with other clients**; it is **not a transaction with full rollback on runtime errors**.

### 8.3. Common Mistake

```text
try {
    eval(script);
} catch (Exception e) {
    // WRONG: assuming nothing was written.
    retryWithoutChecking();
}
```

Properly classify **provably pre-write errors**, **possible post-write errors**, and **unknown execution outcomes**, then apply reconciliation or idempotency accordingly.

## 9. Safe Practice Lab: Proving Post-Write Errors Do Not Roll Back

This experiment runs fast, touches only `lab:lua:006:` keys, and contains no long loops.

### 9.1. Prepare a Key That Will Fail INCR

```redis
SET lab:lua:006:bad-counter "not-a-number"
DEL lab:lua:006:marker
```

### 9.2. Run a Two-Operation Script

```redis
EVAL "redis.call('SET', KEYS[1], 'done'); return redis.call('INCR', KEYS[2])" 2 lab:lua:006:marker lab:lua:006:bad-counter
```

Outcome: the script returns an error like **value is not an integer or out of range** on `INCR`, yet the earlier `SET` already executed.

### 9.3. Inspect the Result

```redis
GET lab:lua:006:marker
GET lab:lua:006:bad-counter
```

Expected:

```text
marker      = "done"
bad-counter = "not-a-number"
```

Assuming "if a Redis script errors, nothing was written" introduces a bug that corrupts business state.

**Design lesson:** read and validate all data and failure-prone conditions before issuing the first write command.

## 10. Validate-First: Reducing Partial-Write Risk

Script design should split logic into two phases:

```text
Phase 1: Validate KEYS, ARGV, data types, value ranges, and conditions.
Phase 2: Perform short, predetermined writes and return result.
```

Inventory reservation example:

```lua
-- KEYS[1] = stock; KEYS[2] = reserved
-- ARGV[1] = quantity (positive integer, bounded by app)
if #KEYS ~= 2 or #ARGV ~= 1 then
    return redis.error_reply('ERR INVALID_ARGUMENT_COUNT')
end

local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty > 1000000 or qty ~= math.floor(qty) then
    return redis.error_reply('ERR INVALID_QUANTITY')
end

local stockRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2])

-- If stock is missing, do not initialize it to 0.
if not stockRaw or not string.match(stockRaw, '^%d+$') then
    return redis.error_reply('ERR INVALID_STOCK')
end

local reserveText = reservedRaw or '0'
if not string.match(reserveText, '^%d+$') then
    return redis.error_reply('ERR INVALID_RESERVED')
end

local stock = tonumber(stockRaw)
local reserved = tonumber(reserveText)

-- Bounds to prevent Lua number precision loss and overflow.
if not stock or not reserved or
   stock > 1000000000 or reserved > 1000000000 then
    return redis.error_reply('ERR VALUE_OUT_OF_RANGE')
end

if stock < qty then
    return 0 -- Insufficient stock; no writes performed.
end

-- All checkable inputs were validated before the first write.
redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
return 1
```

Strengths:
- No iteration over large collections.
- Validates counts, formats, and ranges before writing.
- Uses server-atomic `DECRBY` and `INCRBY`.
- Both keys passed explicitly via `KEYS`.
- Returns `0` for insufficient stock, distinct from validation errors.

**Limitations:** this script only demonstrates one inventory check in Redis. It lacks `reservationId`/idempotency, does not handle external databases, and does not guarantee absolute durability across failovers. Do not use it for payment flows without designing transactions, ownership, and reconciliation.

### 10.1. Lua Numbers and Precision

Lua 5.1 in Redis uses a `number` type commonly backed by double-precision floats; huge integers can lose precision. Never `tonumber` 64-bit amounts/IDs and do arithmetic expecting exact unit precision everywhere. For Redis integer counters, use `INCRBY`/`DECRBY` with safe range checks; for money, rely on transactional stores and exact numeric types.

### 10.2. Validate-First Reduces Risk, Does Not Guarantee Rollback

Even after checking every input, environmental failures can still interrupt writes: ACLs, OOM, quota limits, failover, command errors, version changes, or code bugs. If multiple writes run and a late command unexpectedly fails, Redis does not roll back earlier ones. Test Lua code thoroughly and keep transaction scope small.

## 11. Why Do Long Scripts Happen?

Common anti-patterns:

| Anti-pattern | How it causes bottlenecks | Fix |
| --- | --- | --- |
| `while true do ... end` | No exit condition | Forbid unbounded loops; enforce budgets |
| Iterating every element of a giant Set | Element count exceeds expectations | Client-side pagination, bounded batches |
| `KEYS *` inside script | Scans keyspace, blocks Redis | Explicit key names, dedicated index structures |
| `HGETALL` on a huge Hash | Materializes massive data into Lua | `HMGET` needed fields, or shard the Hash |
| `SMEMBERS` then processing each member | Lua CPU/memory scales with member count | Bounded slices, indexed structures |
| Loop count controlled by user argument | User can request 1 billion iterations | Bound counts and deadlines |
| Cramming a whole day's batch into one `EVAL` | Excessive runtime/CPU | Split into small jobs in the application |
| Many commands inside a Lua loop | Accumulated internal overhead | Use bulk Redis commands or batching |
| Heavy string processing in Lua | CPU, memory, and GC pressure | Process outside Redis or stream/chunk |

### 11.1. A Redis Script Is Not a Background Worker

All Lua computation in `EVAL`/`FCALL` sits directly on Redis's command execution path. If you need to aggregate millions of rows, call HTTP, compute ML embeddings, or build heavy reports, use an external worker and write concise summaries/commands to Redis.

Redis scripting fits **small, atomic decision logic**, not whole data-processing pipelines.

### 11.2. Batches and Cursors Also Require Proper Design

If 100,000 members must be processed, replacing a 100,000-item script with multiple passes of **100 or 1,000 items each** plus application-side checkpoints is usually appropriate. However, splitting across multiple script calls means **the overall batch is no longer atomic as a single unit**; idempotency and intermediate state handling are needed.

`SCAN`/`HSCAN`/`SSCAN` enable multi-step traversal without providing an immutable snapshot over a mutating collection; applications must tolerate duplicates or skipped items per contract and maintain proper checkpoints.

## 12. Enforcing Time Limits by Bounding Work

The ideal is not "Redis kills scripts after 5 seconds," but **"no execution path in the script can consume excessive work."**

Input-budget example:

```lua
local maxItems = 200
local count = tonumber(ARGV[1])
if not count or count < 0 or count > maxItems or
   count ~= math.floor(count) then
    return redis.error_reply('ERR TOO_MANY_ITEMS')
end

-- Illustrative bounded loop without Redis access.
local sum = 0
for i = 1, count do
    sum = sum + i
end
return sum
```

Still, bounding **loop iterations** is not enough if each iteration runs an `O(N)` command or processes huge payloads. Budgets should cover:

1. Maximum number of keys passed.
2. Maximum number of elements/fields read.
3. Maximum String/payload length.
4. Maximum number of Redis commands inside the script.
5. Time complexity of every Redis command invoked.
6. Concurrency limits on script invocations at the app layer.
7. Overall request deadline and retry limits.
8. Benchmarks on worst-case data, not just toy demo data.

### 12.1. Guarding Before Expensive Operations

```lua
local count = redis.call('SCARD', KEYS[1])
if count > 500 then
    return redis.error_reply('ERR SET_TOO_LARGE')
end
-- Only from here consider reading members and processing.
```

`SCARD` reads cardinality in O(1) to avoid `SMEMBERS` on huge Sets. Between the guard and the read inside **the same script**, no other client can interleave—a benefit of Lua isolation. The script must still bound processing and memory.

## 13. Read-Only Scripts and EVAL_RO

Redis 7.0+ provides `EVAL_RO`/`EVALSHA_RO` to run scripts under a **no-writes** contract:

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 lab:lua:006:marker
```

Benefits:
- If the script attempts to write, Redis returns an error because write commands are forbidden in read-only scripts.
- Read-only scripts do not mutate the dataset, so if they become slow/`BUSY`, they can be stopped safely with `SCRIPT KILL` under standard semantics.
- Depending on Redis setup, read-only scripts may be routed to replicas.

**Do not assume** read-only scripts are always cheap: a read-only script scanning millions of items can still push Redis into `BUSY` and hurt availability.

### 13.1. Why Not Just Rely on a Team Promise Not to Write?

With `EVAL`, an accidental refactor adding a `SET` turns a previously safely killable script into `UNKILLABLE` if it hangs after writing. Using `EVAL_RO`/`FCALL_RO` lets the server **enforce the read-only contract** rather than relying solely on team discipline.

Check exact versions, ACLs, and script/function flags on the target server. A function flagged `no-writes` carries matching enforcement.

## 14. SCRIPT KILL Does Not Replace Request Cancellation in Java

A Java endpoint might have a 2-second request timeout while a script runs for 8 seconds. If the client cancels its `Future`/connection at second 2, Redis is not automatically told to kill anything. The script keeps running until completion or external intervention.

```text
HTTP request timeout = 2 s
Redis busy threshold = 5 s
Lua script runtime = 8 s

HTTP may return timeout before Redis even enters BUSY.
The Redis script may keep running 6 s after HTTP already errored.
```

Do not attach `SCRIPT KILL` automatically to every client timeout catch block, because:

- The running script may already have written data → unkillable.
- A Redis node serves multiple apps; `SCRIPT KILL` might target another request's or another app's script.
- Timeouts can stem from network or connection pool exhaustion rather than slow Lua.
- Triggering KILL from end-user requests can become a security/availability vulnerability.
- Retrying after timeout can duplicate side effects.

Better: design bounded scripts, sensible deadlines, rate limits, idempotency, and observable business state.

## 15. Incident Runbook When Redis Returns BUSY

A production runbook should specify clear **execution order and authority**.

### 15.1. Detecting the Incident

Signs:
- Applications begin seeing `BUSY Redis is busy running a script` or a function name.
- Redis latency spikes, requests time out, p99 surges.
- Redis logs show slow-script threshold warnings.
- One Cluster node/shard stops answering normal commands.

Identify **the exact node**, **environment**, **primary/replica role**, **script/function type**, and incident timeline from existing logs/metrics. Do not spam `PING` or `INFO` while Redis is busy; most normal commands will simply reply `BUSY`.

### 15.2. Choosing the Least Destructive Option

```mermaid
flowchart TD
    A[Redis returns BUSY from Lua or Function] --> B{Script or Function?}
    B -->|EVAL/EVALSHA| C[Operator considers SCRIPT KILL]
    B -->|FCALL| D[Operator considers FUNCTION KILL]
    C --> E{Outcome?}
    D --> E
    E -->|OK| F[Inspect app, fix script, reconcile]
    E -->|NOTBUSY| G[Check node, logs, and completed script]
    E -->|UNKILLABLE| H[Escalate to incident commander/DBA]
    H --> I{Can wait for script to finish?}
    I -->|Yes| J[Shed load, monitor, wait per runbook]
    I -->|No, critical outage| K[Assess HA, AOF/RDB, failover, data loss]
    K --> L[High-level infra decision per procedure]
```

Do not treat the diagram as permission for destructive actions. `SHUTDOWN NOSAVE` must be an **approved last resort** once consequences are understood; this lesson provides no hands-on exercise for that command.

### 15.3. Post-Recovery Steps

1. Trace the offending script body, SHA, or function version.
2. Identify the inputs, cardinality, command count, and path causing high cost.
3. Reconcile business requests that timed out or had unknown outcomes.
4. Check for duplicate side effects; never mass-retry blindly.
5. Fix the script to be bounded or move heavy processing to workers.
6. Add worst-case data tests, alerts, and canary rollouts.
7. Update the runbook and review who is authorized to run `SCRIPT KILL`/`FUNCTION KILL`.

## 16. SHUTDOWN NOSAVE: Know What It Means, Never Run It Casually

Redis lists `SHUTDOWN NOSAVE` as a last resort when a script has written data and `SCRIPT KILL` cannot safely stop it. This command **shuts down the entire Redis process** without performing the normal shutdown snapshot save; unpersisted data can be lost. With replicas/Cluster, killing the process triggers failovers, availability changes, and complex recovery decisions.

### 16.1. What It Does NOT Guarantee

- It is not a transactional rollback for the script.
- It does not guarantee prior writes are erased from AOF/replicas.
- It does not revert external systems (HTTP, PostgreSQL, email).
- It does not guarantee failover happens instantly or without data loss.
- It does not fix the root bug that caused the script to hang.

**Never run this command on a real instance just to "learn SCRIPT KILL."** Exercises in this lesson use simulated scenarios and fast-finishing scripts; studying forced shutdowns belongs only in fully isolated labs with backups and admin procedures.

## 17. Scripting in Redis Cluster: KEYS, ARGV, and Hash Slots

In Redis Cluster, scripts receive key lists via `KEYS`; accessed keys must be declared per the Redis scripting contract and obey routing rules. When a script touches multiple keys, they must reside in **the same hash slot** for single-node Cluster execution.

Example:

```text
stock:{sku17}
reserved:{sku17}
```

Both share hash tag `{sku17}`. Conversely:

```text
stock:sku17
reserved:sku17
```

are not guaranteed to share a slot just because they share a suffix.

### 17.1. EVAL and numkeys

Syntax:

```redis
EVAL "<script-body>" numkeys key1 key2 ... arg1 arg2 ...
```

Read-only example:

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:006:marker
```

- `1` means one declared key.
- `KEYS[1]` is the key name.
- `ARGV` holds ordinary parameters, not keys.
- Never construct key names by concatenating `ARGV[1]` or reading a field and assuming arbitrary Cluster key access.

Putting key names in `KEYS` enables proper Redis checks and routing; for multi-tenant data, also validate access permissions and never trust client-supplied keys unchecked.

### 17.2. Why Adding Nodes Does Not Solve a Hot Script

A Redis script executes on the node owning the involved keys. If an entire large tenant's quota lives in one key/hot slot, adding nodes to the cluster **does not split a long script into parallel work**. Partition by key/tenant/aggregate, cap script runtime, and design multi-shard workflows (sagas/orchestration) where needed.

## 18. Java Jedis: Invoking Short Scripts with Bounded Input

This Java example uses `JedisPool` and `eval(script, keys, args)` from common Jedis APIs. It assumes a short quota script and clearly demonstrates passing `KEYS` and `ARGV`, deadlines, and result classification.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class QuotaLimiter {
    private static final String QUOTA_KEY = "quota:{tenant42}:used";

    private static final String LUA = """
        local amount = tonumber(ARGV[1])
        local limit = tonumber(ARGV[2])
        if not amount or not limit or
           amount <= 0 or amount > 1000 or
           limit <= 0 or limit > 1000000 or
           amount ~= math.floor(amount) or
           limit ~= math.floor(limit) then
            return redis.error_reply('ERR INVALID_INPUT')
        end

        local raw = redis.call('GET', KEYS[1])
        local current = 0
        if raw then
            if not string.match(raw, '^%d+$') then
                return redis.error_reply('ERR INVALID_QUOTA_VALUE')
            end
            current = tonumber(raw)
            if not current or current < 0 or current > 1000000 then
                return redis.error_reply('ERR INVALID_QUOTA_VALUE')
            end
        end

        if current + amount > limit then
            return 0
        end
        redis.call('INCRBY', KEYS[1], amount)
        return 1
        """;

    private final JedisPool pool;

    public QuotaLimiter(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean tryConsume(long amount, long limit) {
        if (amount < 1 || amount > 1000 ||
            limit < 1 || limit > 1_000_000) {
            throw new IllegalArgumentException("Invalid quota input");
        }

        try (Jedis jedis = pool.getResource()) {
            Object reply = jedis.eval(
                    LUA,
                    List.of(QUOTA_KEY),
                    List.of(Long.toString(amount), Long.toString(limit))
            );

            long accepted = ((Number) reply).longValue();
            if (accepted == 1L) return true;
            if (accepted == 0L) return false;
            throw new IllegalStateException("Unexpected script response");
        }
    }
}
```

**Scope note:** this quota tracks total `used` without automatic time-window resets. For periodic quotas, design TTL/key lifecycles and key-creation races. If a request retries after a timeout, `INCRBY` can execute twice; add an idempotency key if business rules forbid double consumption.

### 18.1. Java Text Blocks and Versions

This example uses Java text blocks `"""` (Java 15+). On older Java, store Lua source in a constant String/Resource managed by the build; never create distinct scripts by concatenating user IDs/values into Lua code. Dynamic parameters must flow through `KEYS` and `ARGV`.

### 18.2. Do Not Call SCRIPT KILL from Every Catch Block

**Wrong** example:

```java
try {
    jedis.eval(LUA, keys, args);
} catch (Exception timeout) {
    jedis.scriptKill(); // WRONG: may kill another client's script.
}
```

A script may already have written data, causing `SCRIPT KILL` to refuse. Even if it succeeds, it might kill another request's script on the node. Kill authority belongs to **operators/runbooks**, not normal request handlers.

### 18.3. Connection Pools and Timeouts

- Pick socket/command timeouts appropriate for scripts **benchmarked to be short**; never raise them to minutes to hide slow scripts.
- Monitor pool wait, active connections, and `EVAL` p95/p99.
- Timeouts/connection resets do not prove Redis did not run the script; enforce idempotency/reconciliation.
- If Redis is `BUSY` due to another script, many requests can fail together; use circuit breakers/backoff and avoid synchronized retries.
- Connect to Redis with TLS and least-privilege ACLs; API accounts should generally lack `SHUTDOWN`, `CONFIG SET`, or `SCRIPT KILL`.

## 19. EVALSHA, NOSCRIPT, and Cache: Do Not Confuse with Runtime Errors

Two common ways to run Lua scripts:

```redis
EVAL "return ARGV[1]" 0 hello
```

And:

```redis
SCRIPT LOAD "return ARGV[1]"
```

`SCRIPT LOAD` returns the SHA1. Then the app can call:

```text
EVALSHA <SHA1-returned-by-SCRIPT-LOAD> 0 hello
```

When the server lacks the corresponding cached script, `EVALSHA` returns:

```text
NOSCRIPT No matching script. Please use EVAL.
```

This is a **missing loaded script error**, distinct from `BUSY` and post-write runtime errors. The app must reload the script from versioned source and retry cleanly.

### 19.1. Do Not Generate Script Source Per Request

Wrong:

```text
EVAL "return redis.call('GET','user:123')" 0
EVAL "return redis.call('GET','user:124')" 0
EVAL "return redis.call('GET','user:125')" 0
```

Better:

```redis
EVAL "return redis.call('GET',KEYS[1])" 1 user:123
EVAL "return redis.call('GET',KEYS[1])" 1 user:124
```

An immutable script body aids caching/optimization while passing dynamic values via `KEYS`/`ARGV` properly. Redis 7.4+ can evict `EVAL`-loaded scripts; apps must still handle `NOSCRIPT`, restarts/failovers, and reloading.

**Note:** `NOSCRIPT` on `EVALSHA` normally occurs before script execution, though network failures around reloading/re-calling still require business-level idempotency.

## 20. ACL Permissions and Safety When Enabling Scripting

Lua scripting enables executing multiple commands under the client's privileges, which can amplify risk if end users are allowed to supply scripts or keys freely.

### 20.1. Protection Principles

1. Never accept arbitrary Lua source from Internet requests and feed it to `EVAL`.
2. Keep scripts in reviewed, versioned, tested source code.
3. Allow `KEYS` only within valid namespaces/tenants.
4. Validate `ARGV` types, lengths, and value ranges.
5. Restrict scripting commands and key patterns with least-privilege ACLs.
6. Separate operator accounts with kill/config/shutdown privileges.
7. Never log secrets inside Lua/script payloads or error messages.
8. Never run scripts pulled from untrusted sources.

### 20.2. Scripts Cannot Legitimately Bypass ACLs

Scripting must obey the Redis client's ACL permissions for accessed commands and keys. If you hit `NOPERM`, do not fix it by granting `+@all` or blanket admin rights; refine the contract and ACLs to match actual needs.

### 20.3. Tenant Isolation

A script taking `KEYS[1]` from user input can read another tenant's keys if the app does not validate scope. Redis ACL key patterns reduce exposure, yet **end-user authorization** remains the service's job. Derive tenant from verified tokens/sessions, never from unvalidated query parameters.

## 21. Observing Slow Scripts and Root Causes

Metrics to monitor:

| Metric/tool | What it shows | Limitation |
| --- | --- | --- |
| Java `EVAL`/`EVALSHA`/`FCALL` latency | p50/p95/p99 and timeouts | Includes network and pool wait |
| Redis logs | Slow-script threshold warnings | Needs external log shipping to read during `BUSY` |
| `SLOWLOG GET` | Slow server-side commands | May only be queryable after `BUSY` clears |
| `INFO commandstats` | Call counts/time per command | Not automatically tied to business requests |
| `LATENCY DOCTOR` | Configured latency events tracked | Does not replace distributed tracing |
| `FUNCTION STATS` | Running function info and duration | Only works when server accepts commands |
| `INFO memory` | Memory pressure and script-cache metrics | Does not measure Java-side peaks |
| `used_memory_scripts_eval`, `number_of_cached_scripts` | Script cache fields where supported | Does not identify which script is currently running |
| `evicted_scripts` | Cache evictions where supported | Does not measure script runtime |
| Application outcome logs | `requestId`, `eventId`, outcome, idempotency | Must avoid logging PII/secrets |

On a **healthy** Redis:

```redis
SLOWLOG GET 10
INFO commandstats
INFO memory
LATENCY DOCTOR
```

For Functions (when permitted):

```redis
FUNCTION STATS
```

While Redis is `BUSY`, do not assume these commands will respond. Rely on external exporters/logs, per-node dashboards, and pre-incident telemetry.

### 21.1. Separating Server Errors from Application Errors

```text
Application request timeout
    ├── Connection pool exhausted?
    ├── Network/TLS latency?
    ├── Redis CPU/memory pressure?
    ├── Redis BUSY from script?
    ├── Script runtime error?
    └── Side effect committed, reply lost?
```

Seeing a timeout does not automatically blame Redis Lua; correlate logs, traces, command metrics, instance roles, and timestamps.

## 22. Redis Persistence, Replication, and SCRIPT KILL

When Redis scripting writes data, it coordinates with replication and persistence per your Redis version's mechanisms. Guarantees still differ from multi-system durable transactions:

- `EVAL` succeeding does not mean all replicas and AOF/RDB files have synced data under an absolute guarantee.
- Failover/restart can cause lost replies requiring state reconciliation.
- `SCRIPT KILL` succeeding on a non-writing script means that script caused no Redis side effects before stopping; it says **nothing** about prior/subsequent requests or external systems.
- If a script wrote data and returns `UNKILLABLE`, **do not** force-restart/shutdown to "roll back" without understanding retention, AOF, replicas, and data-loss consequences.
- Scripts replicated from a primary to a replica may have distinct kill restrictions; inspect actual error messages.

### 22.1. Prefer Authoritative Stores and Idempotency

For workflows needing once-only execution such as payments, orders, or access grants:
- Attach a stable business ID.
- Record processed markers and results within the same atomic scope where feasible.
- Before retrying after a timeout, look up state by that ID.
- Re-verify against the durable source of truth if Redis is acting as a cache.
- If coordinating PostgreSQL/Redis/external systems, use outbox/saga/reconciliation—never expect Lua to be a distributed transaction.

## 23. Monitoring Execution Time in Redis Functions

Redis Functions help when server-side logic is reused widely and needs clearer library/version governance than `EVALSHA`. However, Functions **do not eliminate** the risk of long scripts:

```text
FCALL my_function 1 some:key ...
    |
    +-- Very long Lua loop
    |
    +-- Redis blocks normal commands
    |
    +-- busy-reply-threshold exceeded → BUSY
    |
    +-- FUNCTION KILL succeeds only before writes
```

### 23.1. The `no-writes` Function Flag

When a function is registered with the read-only flag (per supported API/version), the server blocks write operations and allows invocation via `FCALL_RO`. This expresses the read-only contract explicitly and provides clearer grounds for safe termination.

Do not confuse **"function registered `no-writes`"** with **"function has an automatic 5-second CPU cutoff"**: functions still require bounded logic and benchmarking.

### 23.2. Controlling Library Changes

Good deployment process:
1. Code review; test with large datasets and wrong-type errors.
2. Version library/source and lock down function signatures.
3. Evaluate state migration and client backward compatibility.
4. Deploy to staging, measure p99, run canary.
5. Watch `FCALL` errors, `FUNCTION STATS`, and logs.
6. Keep rollback/runbook ready; avoid instance-wide `FUNCTION FLUSH` as a hasty code swap.

## 24. Safe Hands-On Practice on a Private Redis Instance

**Prerequisites:** A standalone test Redis instance allowing writes to the `lab:lua:006:` namespace. Exercises use only **fast-finishing** scripts—never `CONFIG SET`, `SHUTDOWN NOSAVE`, `SCRIPT FLUSH`, or `FUNCTION FLUSH`. Never run error demonstrations in production.

### 24.1. Reading the Threshold When Authorized

```redis
PING
INFO server
CONFIG GET busy-reply-threshold
```

Observe the Redis version. If a managed service blocks `CONFIG GET`, note `NOT_ALLOWED_BY_POLICY` and ask an operator for the value; do not escalate app account permissions.

### 24.2. Read-Only EVAL with No Side Effects

```redis
SET lab:lua:006:demo 42
EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:006:demo
GET lab:lua:006:demo
```

Expect both reads to return 42. On Redis 7.0+, you can also try:

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 lab:lua:006:demo
```

Use `EVAL_RO` only if supported; it does not turn a writing script into a read-only one.

### 24.3. SCRIPT KILL When No Script Is Running

```redis
SCRIPT KILL
```

In a test environment with **no active script**, it returns `NOTBUSY No scripts in execution right now`. This is **a safe check** of `NOTBUSY` behavior, not a slow-script kill test.

**Never create an infinite loop just to make `SCRIPT KILL` return `OK`.** A hung script can render Redis unavailable; real kill drills belong solely in disposable infra labs with supervision and recovery plans.

### 24.4. Error Before Writing

```redis
SET lab:lua:006:bad-numeric abc
DEL lab:lua:006:precheck-marker
EVAL "local n=tonumber(redis.call('GET',KEYS[1])); if not n then return redis.error_reply('ERR INVALID_NUMBER') end; return redis.call('SET',KEYS[2],n)" 2 lab:lua:006:bad-numeric lab:lua:006:precheck-marker
EXISTS lab:lua:006:precheck-marker
```

Expect `EVAL` to return `INVALID_NUMBER` and `EXISTS` to return `0` because the script validated before writing. This is **a safer pattern** than writing first and checking later.

### 24.5. Error After Writing

```redis
SET lab:lua:006:bad-numeric abc
DEL lab:lua:006:postwrite-marker
EVAL "redis.call('SET',KEYS[1],'written'); return redis.call('INCR',KEYS[2])" 2 lab:lua:006:postwrite-marker lab:lua:006:bad-numeric
GET lab:lua:006:postwrite-marker
```

Expect `EVAL` to fail on `INCR`, yet `postwrite-marker` stays `"written"`. Compare against 24.4 to remember **Lua does not roll back writes before a runtime error**.

### 24.6. redis.pcall for a Handled Error

```redis
EVAL "local r=redis.pcall('INCR',KEYS[1]); if type(r)=='table' and r.err then return 'bad-number' end; return r" 1 lab:lua:006:bad-numeric
```

Expect string `bad-number` with `bad-numeric` unchanged. This demonstrates catching an error with `redis.pcall`; it does not create transactional rollback.

### 24.7. Finite Loop with Bounded Input

```redis
EVAL "local n=tonumber(ARGV[1]); if not n or n<0 or n>100 or n~=math.floor(n) then return redis.error_reply('ERR LIMIT') end; local s=0; for i=1,n do s=s+i end; return s" 0 10
```

Expect `55`. This loop runs at most 100 iterations, is **not** a timeout test, and mutates no dataset keys.

### 24.8. Verifying Script Cache Without Clearing Cache

```redis
SCRIPT LOAD "return ARGV[1]"
```

Save the returned SHA1, then call:

```text
SCRIPT EXISTS <SHA1-from-load>
EVALSHA <SHA1-from-load> 0 hello
```

This is **illustrative syntax**: replace the placeholder with your environment's real SHA1. Expect `SCRIPT EXISTS` to report present and `EVALSHA` to return `hello`.

Never run `SCRIPT FLUSH` to test `NOSCRIPT` on a shared Redis, as it wipes the script cache for all applications.

### 24.9. Cleaning Up Only Practice Keys

```redis
UNLINK lab:lua:006:demo
UNLINK lab:lua:006:marker lab:lua:006:bad-counter
UNLINK lab:lua:006:bad-numeric lab:lua:006:precheck-marker
UNLINK lab:lua:006:postwrite-marker
```

Delete only keys created for this lesson on a test Redis you own. Never run `FLUSHALL`/`FLUSHDB`, never clear global script caches, and never touch keys/services belonging to others.

## 25. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `busy-reply-threshold` as a hard timeout | Script keeps running, Redis blocks requests | Bounded scripts + monitoring, runbook |
| Unbounded loops in script | Redis `BUSY`/hung | Bound iterations, data sizes, complexity |
| `SCRIPT KILL` after script has written | `UNKILLABLE` | Read/validate before writes; follow incident runbook |
| Automatically calling `SHUTDOWN NOSAVE` on `BUSY` | Stops server and risks data loss | Only operator/incident commander decides |
| Assuming runtime errors roll back writes | Partial data state | Validate-first, error checks, idempotency |
| Calling `redis.pcall` and assuming undo occurred | Earlier writes still remain | Handle errors and side effects explicitly |
| Retrying `EVAL` immediately after client timeout | Business effect may execute twice | Unknown outcome, idempotency, reconciliation |
| Calling `SCRIPT KILL` on every HTTP timeout | Can hit another request's script | Separate permissions / operator runbook |
| Confusing `SCRIPT KILL` with `FUNCTION KILL` | Fails to target the active execution type | Distinguish `EVAL` vs. `FCALL` |
| Confusing `SCRIPT FLUSH` with kill | Wipes cache for other apps | Never use `FLUSH` in `BUSY` incidents |
| Skipping Cluster hash-slot checks | `CROSSSLOT` or routing failures | Explicit `KEYS`, shared hash tags |
| Stuffing key names into `ARGV` | Breaks scripting contract/ACL/routing | Pass keys via `KEYS` |
| Running API accounts with admin rights | Risk of instance-wide availability loss | Least privilege / ACLs |
| Calling `KEYS *` or unbounded `SMEMBERS` in Lua | CPU/memory blow-up | Redesign data model and batch bounds |
| Raising `CONFIG SET` threshold to hide bugs | Worse p99 and longer lockups | Fix the script and benchmark worst-case |
| Treating `NOTBUSY` as "no errors occurred" | Script may have finished and mutated state | Inspect logs, state, and reconcile |
| Failing to follow up after recovery | Same bug recurs on similar input | Metrics, tests, rollout, and runbook |

## 26. Self-Check Questions

**Q1.** What does Redis guarantee when executing a Lua script with two write commands? Does it auto-rollback if the second command fails?

**Q2.** Does `busy-reply-threshold = 5000` mean Redis stops `EVAL` after exactly 5 seconds? Explain.

**Q3.** When Redis is `BUSY`, do other clients calling `PING` or `GET` get normal responses? Why?

**Q4.** When can `SCRIPT KILL` succeed? Why won't Redis kill a script that has written data?

**Q5.** How do `NOTBUSY` and `UNKILLABLE` differ? How should each be handled?

**Q6.** Why must `SHUTDOWN NOSAVE` never be treated as a rollback or default response?

**Q7.** A Redis Function invoked via `FCALL` is running slowly. Which command attempts to stop it? Are the rules similar to `SCRIPT KILL`?

**Q8.** How do `redis.call` and `redis.pcall` differ when a Redis command errors? Does `pcall` undo prior writes?

**Q9.** A script runs `SET marker done` then `INCR badCounter`, where `badCounter` holds text. After the error, can `marker` still equal `done`?

**Q10.** Java times out after `EVAL`. Can you conclude the script wrote nothing? What is needed for safe retries?

**Q11.** Why should `SCRIPT KILL` never be called from every request handler on timeout?

**Q12.** A script loops 100 times, calling `HGETALL` on a giant Hash each time. Will it always be fast?

**Q13.** From Java, why must key names go in `KEYS` and numeric params in `ARGV`? What matters in Cluster?

**Q14.** What problem does `EVAL_RO` solve? Does it guarantee read-only scripts always finish under 5 seconds?

**Q15.** Redis 7.4+ can evict cached scripts. What is `NOSCRIPT`, and how does handling it differ from `BUSY`?

**Q16.** Does raising `busy-reply-threshold` turn an unbounded script into a bounded one? Name two root-cause fixes.

**Q17.** Should Lua scripts replace PostgreSQL transactions and external payment logic to achieve exactly-once?

**Q18.** After `SCRIPT KILL` returns `OK`, what must an operator verify before normal traffic resumes?

**Q19.** One Cluster node is `BUSY`, while another node returns `NOTBUSY` to `SCRIPT KILL`. What does this indicate?

**Q20.** Can a function flagged `no-writes` still trigger `BUSY`? Why?

### Suggested Answers

1. **Isolated execution**, no interleaving; no rollback on post-write runtime errors.
2. No; it is a busy-reporting threshold—the script keeps running.
3. Past the threshold, most normal commands receive `BUSY`; Redis reserves an emergency control path.
4. When the script has not written yet; killing mid-write would leave partial state and violate atomicity.
5. `NOTBUSY`: no script running; `UNKILLABLE`: ineligible to kill, follow DBA/incident runbook.
6. It stops the server, risks data loss, and does not undo external systems.
7. `FUNCTION KILL`, also only safe before writes.
8. `call` raises an exception, `pcall` returns an error reply; neither rolls back.
9. Yes, `marker` remains `done`.
10. No; outcome is unknown, requiring business IDs and idempotency/reconciliation.
11. It targets whatever script is running on the node, can disrupt other requests, and does not prove the timeout's cause.
12. No; small loop count can still hide huge per-iteration cost.
13. `KEYS` governs routing/ACL/contract, `ARGV` carries data; multi-key calls must satisfy hash-slot rules.
14. Enforces read-only and supports safe kill; provides no hard CPU timeout.
15. Missing SHA in cache—reload source and retry appropriately; unlike a server-blocking script.
16. No; bound work/inputs and offload heavy batches to workers.
17. No; use DB transactions, outbox/saga, idempotency, and an authoritative store.
18. Verify Redis health, fix the script root cause, reconcile unknown-outcome requests, and monitor.
19. Targeting the wrong node or per-node differences; identify the actual shard.
20. Yes; slow reads, scans, or computations still block Redis even without writes.

## 27. Pre-Production Checklist for Scripts

| Area | Mandatory check | Evidence |
| --- | --- | --- |
| Correctness | Validate before writing; runtime errors leave no corrupt state | Unit/integration error-scenario tests |
| Boundedness | Loops, key counts, payloads, cardinality all bounded | Static review and worst-case tests |
| Atomicity | All decision conditions inside the script | Concurrency tests |
| Idempotency | Retries after timeouts do not double-apply effects | Business ID and dedup tests |
| Performance | p95/p99, CPU, contention, slowlog | Benchmarks on large datasets |
| Client | Socket timeouts, pooling, circuit breakers | Load/failure tests |
| Cluster | `KEYS` share a slot, routed to right node | Cluster integration tests |
| ACL | Only required commands and keys permitted | Least-privilege review |
| Persistence | Data loss/failover behavior evaluated | Recovery tests and backups |
| Operations | `BUSY` runbook, operator-only kill, no auto-shutdown | Isolated drills and alerts |
| Rollout | Script/function versioning, canary, rollback | Release checklist |
| Observability | Script SHA/function version, request ID, errors | Metrics/traces/logs without PII |

If you cannot prove a script has a **reasonable upper bound on CPU and data**, it does not belong on a production Redis hot path—even if a toy demo runs fast.

## References

- [Redis Programmability — atomicity, slow scripts, and busy-reply-threshold](https://redis.io/docs/latest/develop/interact/programmability/)
- [Redis BUSY error — 5-second threshold and mitigation](https://redis.io/docs/latest/develop/reference/errors/common/busy/)
- [Redis SCRIPT KILL — conditions permitting termination](https://redis.io/docs/latest/commands/script-kill/)
- [Redis FUNCTION KILL — stopping non-writing functions](https://redis.io/docs/latest/commands/function-kill/)
- [Redis Lua API reference — redis.call and redis.pcall](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis scripting with Lua — EVAL, caching, errors, and debugging](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Functions — lifecycle and FCALL](https://redis.io/docs/latest/develop/programmability/functions-intro/)
- [Redis EVAL — KEYS/ARGV and version cache](https://redis.io/docs/latest/commands/eval/)
- [Redis EVAL_RO — read-only eval](https://redis.io/docs/latest/commands/eval_ro/)
- [Redis SCRIPT LOAD — managing script cache](https://redis.io/docs/latest/commands/script-load/)
- [Redis SCRIPT EXISTS — inspecting SHAs in cache](https://redis.io/docs/latest/commands/script-exists/)
- [Redis FUNCTION STATS — observing functions](https://redis.io/docs/latest/commands/function-stats/)
- [Redis server errors — BUSY, UNKILLABLE, and NOTBUSY](https://redis.io/docs/latest/develop/reference/errors/all/redis/)
- [Redis Cluster specification — hash slots and multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — running Lua scripts with Java](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis persistence — RDB/AOF and failover](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Key takeaway:** `busy-reply-threshold` is a **warning/`BUSY` threshold**, not a hard timeout. `SCRIPT KILL` and `FUNCTION KILL` safely stop only scripts/functions **that have not written data**; `UNKILLABLE` must never be "fixed" with automatic shutdowns. Lua gives **isolation** across multiple commands, yet **does not roll back prior writes on runtime errors**. Keeping scripts small, validating before writing, bounding inputs, ensuring idempotency on timeouts, and keeping an operational runbook are prerequisites for safe scripting in real Redis systems.
