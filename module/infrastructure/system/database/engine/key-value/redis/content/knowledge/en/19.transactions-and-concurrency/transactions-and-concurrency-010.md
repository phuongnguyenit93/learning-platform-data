# Designing Safe Operations Under Concurrent Requests

## 1. Why Is a Fast Redis Command Not Enough to Avoid Concurrency Bugs?

Redis provides String, Hash, Set, Sorted Set, and Streams data structures with commands such as GET, INCR, HINCRBY, SADD, ZADD, and XADD. Many commands **execute atomically at the single-command level on a Redis primary**, making them ideal for Java systems handling high concurrent request volume. However, **a sequence of multiple separate Redis commands does not automatically become an atomic business operation**.

Consider a ticketing feature: Redis stores remaining tickets under key **tickets:concert:42:available**, initially equal to 1. Two requests A and B run concurrently:

~~~text
T0: Redis GET tickets:concert:42:available = 1

Request A: GET -> 1        Request B: GET -> 1
Request A: "available"     Request B: "available"
Request A: SET -> 0        Request B: SET -> 0

Both requests report "booking succeeded"
Yet the system only had one ticket to begin with.
~~~

The bug is not Redis executing **SET** halfway. Each SET is atomic, yet the condition "are tickets available?" was checked via GET at **a different point in time** than the SET. State can change between the two calls.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant B as Request B
    A->>R: GET stock
    R-->>A: 1
    B->>R: GET stock
    R-->>B: 1
    A->>R: SET stock 0
    R-->>A: OK
    B->>R: SET stock 0
    R-->>B: OK
    Note over A,B: Both believe they booked 1 ticket
~~~

**The goal of this lesson** is to design operations so that even with concurrent requests, workers, and Redis clients, the system upholds **business invariants** and handles network failures, retries, TTLs, failovers, and side effects in external systems.

After this lesson, you will be able to:

1. Identify **lost updates**, **check-then-act**, stale-data overwrites, and double processing.
2. Distinguish **atomic commands**, **MULTI/EXEC**, **WATCH**, **Lua scripts**, and **distributed locks**.
3. Choose concurrency controls suited to each Redis data model.
4. Build a conditional inventory deduction operation that resists duplicate retries using a request ID.
5. Implement a Java Lettuce pattern using optimistic locking, bounded retries, and indeterminate-outcome resolution.
6. Understand guarantee boundaries with Redis Cluster, TTL, eviction, replication, and systems outside Redis.

## 2. Design from Business Invariants, Not from Redis Command Names

### 2.1. What Is an Invariant?

An **invariant** is a condition that must always hold true over valid business state, regardless of request ordering.

| Business Domain | Invariant to Preserve | Risk Under Concurrent Requests |
| --- | --- | --- |
| Ticketing | **available ≥ 0**, each ticket issued at most once | Two requests oversell inventory |
| Points wallet | Non-negative balance, never overdrawn | Two deductions read the same stale balance |
| Profile update | No lost updates from stale reads | Last writer overwrites another writer's changes |
| High-score leaderboard | Score increases only on a new personal best | Lower-score request overwrites higher score |
| Payment processing | One request ID never triggers side effects twice | Timeout causes duplicate payment retry |
| Schedule slot allocation | At most one owner per time slot | Check-then-create races |
| Temporary job lock | Only valid owner acts within leased duration | Lock expires while stale worker still runs |

Redis provides building blocks to maintain invariants, yet **the application must state the invariant precisely first**. For instance, do not pick `ZADD GT` merely because it is atomic if business rules allow scores to drop after penalties—in that case, "scores always increase" is no longer a valid invariant.

### 2.2. Boundaries of Atomicity

Redis typically processes one command on a primary in a well-defined order. Keep these concerns distinct:

- **One atomic command:** other requests cannot interleave between internal steps of that command.
- **Multiple commands in a Redis transaction:** can be grouped so Redis executes them consecutively inside EXEC without other commands interleaving between queued steps.
- **Conditions depending on current state:** checks and updates must sit in the same atomic unit or use optimistic mechanisms like WATCH.
- **Durability after failure:** atomicity during processing **does not mean** records are guaranteed to survive failover or power loss.
- **Side effects outside Redis:** Redis does not automatically roll back a SQL transaction, payment API, or email if a Redis command fails.

Never treat the word "transaction" as a blanket guarantee covering all relational ACID properties. Always verify **isolation**, error handling, durability, key scope, and application behavior.

### 2.3. Safety vs. Liveness

Both goals matter:

- **Safety:** never issue two tickets for a single remaining seat; never let stock drop below 0.
- **Liveness:** valid requests do not wait forever, pending work progresses, conflicts have retry policies, and systems have recovery paths.

A lock held indefinitely might prevent conflict errors while stalling every other request. An unbounded CAS retry loop can keep colliding without making progress. Proper designs pair **invariants** with **timeouts, retry budgets, and fallbacks**.

## 3. Common Concurrency Failure Patterns

### 3.1. Lost Update: Two Clients Use the Same Stale Read

~~~text
Counter = 10
A reads 10, computes 11
B reads 10, computes 11
A SET 11
B SET 11
Result = 11, yet 2 increments occurred -> expected 12
~~~

The simplest solution is **INCR**: folding read–add–write into a single atomic Redis command.

### 3.2. Check-Then-Act (TOCTOU)

~~~text
IF GET available > 0:
    DECR available
    report success
~~~

Both requests can pass the check before either decrements. **DECR** itself is atomic, yet contains no condition "decrement only when available ≥ 1"; the value can fall to **-1** without a guard.

The fix requires **evaluating the condition and writing within one uninterrupted operation**, such as Lua or WATCH/MULTI/EXEC.

### 3.3. Stale Snapshots and Overwriting Others' Fields

Consider a Hash:

~~~text
user:42 -> {name: "An", city: "Ha Noi", _rev: 7}
~~~

Client A fetches a snapshot and changes **name**; Client B changes **city**. If both write back the entire Hash from stale snapshots, the later writer can overwrite the earlier writer's field change.

When fields are independent, calling **HSET on only the modified field** narrows the overwrite scope. When multiple fields form a joint invariant, use **revision + CAS** so updates succeed only against the read version.

### 3.4. Double Processing on Retry After Timeout

~~~text
A sends INCR orders:processed
Redis increments successfully
Reply is lost on the network
A times out and sends INCR again
Redis increments a second time
~~~

Atomicity of `INCR` **does not mean** an HTTP request applies only once. For operations with non-idempotent side effects, you need a **request ID** and a place to record processed outcomes sharing the same atomic boundary as the state mutation.

### 3.5. Stale Lock Holder Continues Working After Expiration

Worker A acquires a lock with a 10-second TTL, then pauses for 20 seconds. Redis expires the lock and Worker B acquires a fresh lock; Worker A wakes up and can still write to the database unless the target resource checks **fencing/versioning**. Holding a distributed lock does not automatically make all downstream actions safe.

## 4. Choosing Tools by Invariant Type and Contention Level

| Requirement | Usually Appropriate Tool | Notes |
| --- | --- | --- |
| Unconditional increment or decrement | **INCRBY/DECRBY**, **HINCRBY** | Single atomic command; does not block negative values itself |
| Add element only if absent | **SADD**, **SET NX** per scope | Set members and Redis keys have distinct semantics |
| Keep highest score for a member | **ZADD GT** | Score condition per member, not general version CAS |
| Update multiple fields of one Hash together | **HSET multiple field/value pairs** | Atomic single command, does not check expected revision itself |
| Fixed sequence of operations, no branching on results | **MULTI/EXEC** | No automatic rollback on runtime errors |
| Read data, decide on client, write if unmodified | **WATCH/MULTI/EXEC** | Optimistic locking; can abort and retry |
| Check condition then write multiple ops in Redis | **Lua script / Redis Function** | Atomic in one execution; keep runtime bounded |
| Prevent re-processing the same request ID | **Idempotency record + atomic op** | Must handle timeouts and retain record long enough |
| Coordinate long jobs with external side effects | **Lease/lock + fencing/idempotency** | SET NX PX does not protect DB from stale lock owners alone |
| Transactions spanning DB and Redis | **Outbox/inbox, state machine, compensation** | Redis transactions do not cover external databases |

**Guiding rule:** pick **the simplest solution satisfying the invariant**; never slap a distributed lock onto every command by default. If `INCRBY` or `ZADD GT` fully satisfies the requirement, external locks only add contention and complexity.

## 5. Built-In Atomic Commands: Use Them Before Writing Custom Transactions

### 5.1. INCR, DECR, HINCRBY

~~~bash
redis-cli -p 6379 SET lab:conc:views 10
redis-cli -p 6379 INCR lab:conc:views
redis-cli -p 6379 INCRBY lab:conc:views 5
redis-cli -p 6379 GET lab:conc:views
~~~

Results in order: 11, 16, final value 16. Two clients calling `INCR` concurrently on the same primary do not read 10 and overwrite each other as in the earlier GET/SET example.

With a Hash:

~~~bash
redis-cli -p 6379 HINCRBY lab:conc:stats clicks 1
redis-cli -p 6379 HINCRBY lab:conc:stats clicks 5
redis-cli -p 6379 HGET lab:conc:stats clicks
~~~

`HINCRBY` initializes an integer field if missing and increments atomically. Still, if stock must stay **≥ 0**, calling `DECRBY` freely can push it negative. Atomicity **does not mean enforcing every business rule automatically**.

### 5.2. SET NX and XX with TTL

~~~bash
# Create key only if absent, expiring after 30 seconds.
redis-cli -p 6379 SET lab:conc:claim:order-42 worker-A NX PX 30000
redis-cli -p 6379 SET lab:conc:claim:order-42 worker-B NX PX 30000
redis-cli -p 6379 PTTL lab:conc:claim:order-42
~~~

The first call returns `OK`; the second returns nil/null while the key exists. **`SET ... NX PX ...`** checks absence, assigns value, and sets TTL in **one command**—safer than separate `SETNX` and `EXPIRE` which leave a crash window between commands.

`SET NX` works well for conditional markers/keys/leases when a key is absent. It does not replace verifying the rightful lock owner when **releasing** or **renewing** a lock; never issue a blind `DEL` just because a client once held the lock.

### 5.3. Conditional SADD, HSET, and ZADD

~~~bash
redis-cli -p 6379 SADD lab:conc:members user-42
redis-cli -p 6379 SADD lab:conc:members user-42
redis-cli -p 6379 HSET lab:conc:user:42 name An city Hue
redis-cli -p 6379 ZADD lab:conc:highscore GT CH 120 user-42
~~~

- **SADD** inserts only new members into a Set, returning 0 if already present.
- **HSET** updates specified fields in one command instead of writing back an entire stale Hash.
- **ZADD GT CH** protects a non-decreasing score invariant on a single primary, **provided all writers obey the rule**. Returns 1 when a member is added or score changed; returning 0 is not an error.

These commands act on **one key at a time**. When an invariant spans **two keys** or requires client-side state checks, choose a broader atomicity boundary.

## 6. MULTI/EXEC: Consecutive Execution Without Client Branching

### 6.1. How Redis Transactions Work

Redis supports:

~~~text
MULTI
  <command 1>
  <command 2>
  ...
EXEC
~~~

After **MULTI**, valid commands are **queued** and typically return **QUEUED**. When the client calls **EXEC**, Redis executes queued commands in order without allowing commands from other clients to interleave among the transaction's steps on the same primary. **DISCARD** drops the queued list and exits transaction mode.

Example:

~~~bash
# Use interactive redis-cli so all lines share the SAME connection.
redis-cli -p 6379

MULTI
INCR lab:conc:orders:count
HSET lab:conc:order:901 status accepted
EXEC
~~~

Both Redis commands inside `EXEC` run consecutively in order. However, **MULTI does not understand** business rules: it does not let you write "GET stock, only DECR stock if > 0" as pure Redis CLI conditional branching inside the same transaction.

### 6.2. Do Not Rely on Results of QUEUED Commands

Flawed concept:

~~~text
MULTI
GET stock              -> QUEUED, does not return stock yet
IF stock > 0 ...        -> not valid Redis transaction conditional syntax
DECR stock             -> QUEUED, runs unconditionally on EXEC
EXEC
~~~

**GET inside MULTI does not immediately return a value for Java to inspect before queuing the next command.** Results appear only when `EXEC` completes. When decisions depend on data, read before `MULTI` and use **WATCH** to guard against changes, or move the logic into Lua / Redis Functions.

### 6.3. MULTI/EXEC Does Not Roll Back Failing Runtime Commands

Redis transactions are **not** SQL transactions with general rollback. Distinguish:

| Error Moment | Typical Behavior |
| --- | --- |
| Syntax/argument error while queuing | Redis records queue error; EXEC can reject entire transaction with **EXECABORT** |
| Syntactically valid command failing at execution (e.g., WRONGTYPE) | That command returns an error in the EXEC reply; **other commands can still execute** |
| WATCH detects a modified key | **EXEC aborts**, skips queued commands; client receives protocol abort/null |
| Connection drops after sending EXEC | Client may **not know** whether EXEC ran; never blindly retry |

Runtime error example:

~~~text
SET lab:conc:string hello
MULTI
INCR lab:conc:counter
LPUSH lab:conc:string x      # WRONGTYPE at runtime
INCR lab:conc:other
EXEC
~~~

`LPUSH` errors because the key is a String, yet both `INCR` commands can succeed. **Never assume pre-error writes are undone.** In production, validate types/schemas beforehand and design repair paths for partial execution under Redis semantics.

### 6.4. Decode EXEC Replies Per Command

`EXEC` returns a collection of replies matching queued command order (or an abort status). If Java only checks "EXEC didn't throw an exception," runtime errors embedded inside individual command results can go unnoticed.

When implementing:

1. Track the order of queued commands.
2. Verify each command's expected reply type.
3. Distinguish **WATCH abort** from **runtime error** and **ambiguous timeout**.
4. Confirm business success only when all required replies match the contract.

## 7. WATCH + MULTI/EXEC: Optimistic Locking and CAS

### 7.1. WATCH Verifies Keys Didn't Change Between Read and Write

**WATCH** marks one or more keys for monitoring. If any watched key changes before `EXEC`, Redis forces `EXEC` to **abort** so decisions are not applied over stale snapshots.

Conceptual workflow:

~~~mermaid
flowchart TD
    A["WATCH key"] --> B["GET/HGET current data"]
    B --> C{"Business condition met?"}
    C -- "No" --> D["UNWATCH + return business result"]
    C -- "Yes" --> E["MULTI + queue writes"]
    E --> F["EXEC"]
    F --> G{"Did EXEC abort?"}
    G -- "Yes" --> H["Backoff + re-read from start"]
    H --> A
    G -- "No" --> I["Inspect all replies + finish"]
~~~

The "key remained unchanged" check runs in Redis **at EXEC time**, without holding a shared Java mutex across processes. Two requests can both WATCH/GET, and whichever calls EXEC second aborts if the first modified the watched key.

### 7.2. Example: Selling the Last Ticket with WATCH

On an interactive Redis connection, initialize:

~~~bash
redis-cli -p 6379 SET lab:conc:stock 1
~~~

Terminals A and B can use two connections to reproduce the race:

~~~text
Terminal A: WATCH lab:conc:stock
Terminal A: GET lab:conc:stock                 -> "1"
Terminal B: WATCH lab:conc:stock
Terminal B: GET lab:conc:stock                 -> "1"

Terminal A: MULTI
Terminal A: DECR lab:conc:stock                -> QUEUED
Terminal A: EXEC                              -> [0]

Terminal B: MULTI
Terminal B: DECR lab:conc:stock                -> QUEUED
Terminal B: EXEC                              -> aborted/null because key changed
~~~

When B actually re-reads after A wins, it sees `stock=0` and must reject the booking instead of trying `DECR` again. **WATCH does not stop negative numbers itself**: the client remains responsible for checking stock before `MULTI` and queuing writes only when sufficient.

### 7.3. WATCH Tracks Keys, Not Individual Hash Fields

~~~bash
WATCH lab:conc:user:42
HGET lab:conc:user:42 _rev
~~~

If another client updates a different field **inside the same Hash key**, WATCH can still abort EXEC. That happens because Redis monitors **the key**, not the field. On a hot entity with independent fields, this can trigger **false business contention** (unrelated changes aborting transactions).

Ways to reduce contention:

- Call `HSET` directly on independent fields if no cross-field invariant check is needed.
- Split independent state into separate keys **when business contracts allow**.
- Or place exact field/revision checks inside Lua so unrelated changes do not abort.

### 7.4. WATCH Can Abort Due to Expiration or Eviction

WATCH does not respond only to manual `SET`/`DEL` commands. **A key expiring or getting evicted** can abort a WATCH transaction; starting in **Redis 6.0.9**, expiration is treated as a modification that can trigger WATCH abort.

Thus, when doing CAS on keys with TTLs:

- Do not assume every aborted EXEC means "another worker wrote a business update."
- After an abort, re-read state and distinguish a vanished key from a changed revision.
- Do not blindly recreate a missing key with the same old revision if **ABA** protection (deleted and recreated with matching value) is needed.

### 7.5. Retrying WATCH Must Be Bounded

A proper CAS loop must never run forever:

~~~text
for attempt = 1..MAX_ATTEMPTS:
    WATCH key
    read current state
    if business rule denies: UNWATCH; return DENIED
    MULTI; queue writes
    result = EXEC
    if committed: return SUCCESS
    backoff + jitter
return CONFLICT_OR_BUSY
~~~

**Jittered backoff** reduces the chance of workers repeatedly colliding in lockstep. However, when a request sends EXEC and **times out**, that differs from a confirmed abort: EXEC may have succeeded. For non-idempotent side effects, verify via **request ID / idempotency record** or return an indeterminate status instead of treating it as a conflict and rerunning.

## 8. Lua Scripts and Redis Functions: Condition and Write in One Turn

### 8.1. When Should Logic Move into Redis?

When an operation must evaluate conditions right before updating, all needed data resides in Redis, and key placement obeys constraints, a **Lua script** is concise:

~~~text
EVAL script numkeys key [key ...] arg [arg ...]
~~~

The script can **GET**, evaluate in Lua, and **DECRBY/HSET/SET** before yielding to other clients' commands. Other Redis commands cannot interleave among steps while the script runs on the server.

Illustrative example:

~~~lua
-- KEYS[1]: stock key
-- ARGV[1]: requested quantity
local raw = redis.call('GET', KEYS[1])
if not raw then return -2 end

local stock = tonumber(raw)
local qty = tonumber(ARGV[1])
if not stock or not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply('ERR invalid stock or quantity')
end
if stock < qty then return 0 end

redis.call('DECRBY', KEYS[1], qty)
return 1
~~~

Convention:

- **1**: stock deducted successfully.
- **0**: insufficient stock, nothing deducted.
- **-2**: stock key uninitialized.
- **Error reply**: invalid numeric data or input.

When two requests race for the last ticket, the script lets only the first see sufficient stock and decrement to 0; the second sees 0 and returns 0. No interleaving window exists between `GET` and `DECRBY`.

### 8.2. Important Limitations of Lua

- **Scripts execute atomically with respect to other Redis commands**, yet long scripts block other server operations; avoid large loops and heavy work.
- **Runtime errors do not automatically roll back writes executed prior to the error.** Validate key types, arguments, and invariants before writing, and note resource errors can still happen.
- Never make network/SQL/external API calls from inside Lua running in Redis; Redis scripts are not distributed transaction environments.
- In Redis Cluster, keys accessed by scripts must obey **appropriate hash-slot constraints** and be properly declared; never construct "hidden" keys dynamically to dodge routing.
- Scripts must define clear outcomes and error cases, be versioned, and be tested concurrently against a real server.

### 8.3. EVALSHA and Redis Functions

For frequently executed scripts, clients can cache the script and call **EVALSHA** to avoid resending full source each request; if the server cache lacks the script, it returns **NOSCRIPT** and the client must reload it.

On Redis versions supporting **Redis Functions** (Redis 7+), shared logic can be packaged as libraries and invoked via **FCALL**. Functions manage server-side code differently from the script cache; they **do not** turn cross-system operations into durable transactions or bypass hash-slot restrictions.

### 8.4. Choosing Between WATCH and Lua

| Aspect | WATCH/MULTI/EXEC | Lua/Redis Function |
| --- | --- | --- |
| Where does conditional logic live? | Java reads and decides | Redis checks and writes directly on server |
| Contention | EXEC aborts and retries | Operations serialize per script turn |
| Round trips | Multiple: WATCH, read, MULTI, EXEC | Usually one EVAL/FCALL call once loaded |
| Complex Java logic | Easy to integrate app validation/data | Keep logic short; no external I/O |
| Runtime errors | EXEC commands can fail partially | Script errors can leave pre-error writes behind |
| Atomicity scope | Same Redis instance / valid slot | Same Redis instance / valid slot |

For comparing numbers and updating a few keys, **Lua** is usually simpler. When business rules require reading data and running complex Java algorithms, **WATCH** can be easier to maintain, provided bounded retries, fallbacks, and idempotency exist.

## 9. Idempotency: Safely Handling Resent Requests

### 9.1. Why "One Atomic Execution" Is Not Enough

Suppose a booking request for two tickets carries ID **req-901**. The server receives it, deducts stock, and loses the HTTP response. The client retries the same request ID:

~~~text
Client -> Java -> Redis: request req-901, qty=2
Redis deducts 2 and returns SUCCESS
Java/crash/network loses response
Client retries: req-901, qty=2
~~~

If logic only checks **enough stock remains**, one request can deduct stock twice if tickets remain on retry. **Idempotency** means reapplying **the same business operation** never duplicates side effects, and can return the previously determined outcome.

Create a unique **idempotency key** within the business scope—such as **tenant + operation type + request ID**. Never use user ID as request ID if one user is allowed to place multiple orders.

### 9.2. Record the Outcome Within the Same Atomic Boundary as Redis Mutations

Model:

~~~text
stock:{concert-42}          -> String "3"
idem:{concert-42}:requests -> Hash:
                              req-901 -> "OK:2"
                              req-902 -> "DENIED"
~~~

Both keys share **hash tag {concert-42}** so one script can access them in Redis Cluster. Using a Hash is illustrative; real systems must bound request-history size and retention.

Pseudocode:

~~~text
handle(requestId, qty):
    if requestId already exists in idem:
        return stored outcome
    if qty invalid or stock uninitialized:
        return error
    if stock < qty:
        record DENIED per policy
        return DENIED
    deduct qty from stock
    record OK for requestId
    return OK
~~~

Checking **request ID + checking inventory + recording outcome** must all happen inside **the same atomic execution unit** to prevent two concurrent requests with the same ID from both being accepted. Splitting into independent round trips (`HGET request → GET stock → DECRBY stock → HSET request`) leaves a race condition.

### 9.3. Sample Script: Keeping Stock Non-Negative and Blocking Duplicates

~~~lua
-- KEYS[1]: stock:{concert-42}
-- KEYS[2]: idem:{concert-42}:requests
-- ARGV[1]: validated request ID
-- ARGV[2]: ticket quantity, positive integer in safe numeric range

local requestId = ARGV[1]
local qty = tonumber(ARGV[2])
if not requestId or requestId == '' then
    return redis.error_reply('ERR empty request ID')
end
if not qty or qty < 1 or qty ~= math.floor(qty)
        or qty > 9007199254740991 then
    return redis.error_reply('ERR invalid quantity')
end

local stockType = redis.call('TYPE', KEYS[1]).ok
local idemType = redis.call('TYPE', KEYS[2]).ok
if stockType ~= 'string' or
        (idemType ~= 'none' and idemType ~= 'hash') then
    return redis.error_reply('ERR unexpected key type')
end

local existing = redis.call('HGET', KEYS[2], requestId)
if existing then
    -- 2 = request ID already processed; return prior outcome.
    return {2, existing}
end

local stock = tonumber(redis.call('GET', KEYS[1]))
if not stock or stock < 0 or stock ~= math.floor(stock)
        or stock > 9007199254740991 then
    return redis.error_reply('ERR invalid stock value')
end

if stock < qty then
    redis.call('HSET', KEYS[2], requestId, 'DENIED')
    return {0, 'DENIED'}
end

redis.call('DECRBY', KEYS[1], qty)
redis.call('HSET', KEYS[2], requestId, 'OK:' .. ARGV[2])
return {1, 'OK:' .. ARGV[2]}
~~~

**Response convention:**

| Result | Meaning |
| --- | --- |
| **{1, "OK:2"}** | First time processing request; deducted 2 tickets |
| **{0, "DENIED"}** | First time processing request, insufficient stock; recorded denial |
| **{2, "OK:2"}** | Request ID already processed earlier; returns old result without deducting again |
| **{2, "DENIED"}** | Request ID previously denied; does not re-evaluate stock for the same ID |
| **Error reply** | Invalid input/key or server error; not treated as a business denial |

**This is a teaching pattern, not a complete production payment protocol.** Most data errors are checked before writing, yet Redis Lua **does not roll back** on runtime errors, OOM, or write failures between **DECRBY** and **HSET**. When higher reliability is required, control memory config, failover, persistence, and reconciliation/rebuild capability—or use a data store with stronger transactional guarantees.

Additionally, because Redis Lua represents numbers as floating-point values, large integers must be constrained within exact safe ranges or handled differently. **Never** use this script for currency/financial units requiring exactness or quantities exceeding safe bounds.

### 9.4. Remember the Payload Associated with a Request ID

Real systems must prevent:

~~~text
req-901, qty=2  -> stored OK:2
req-901, qty=5  -> treated as retry and returns OK:2
~~~

The second case is **reusing a request ID with a different payload**, not a valid retry. Store a **hash/canonical representation of the payload** and compare it atomically. If the payload differs, return **`IDEMPOTENCY_KEY_REUSED`** rather than returning a stale result for different inputs.

Canonicalization must include tenant, action type, SKU, qty, and key business fields; never hash uncanonicalized JSON with arbitrary key ordering.

### 9.5. Retention of Idempotency Records

If records are purged too early, late retries look like fresh requests and deduct stock again. In a Hash holding many request IDs under one key, **EXPIRE applies to the entire key**, not individual fields on separate schedules. Common approaches:

- Create **one key per request ID** with a TTL covering the max retry window; ensure stock + marker share a slot when using scripts.
- Use a Hash with retention cleanup jobs tracking timestamps/metadata carefully to avoid deleting active records.
- Store idempotency in a durable database with unique constraints when replay/reconciliation horizons are long or external systems are involved.

Relying on a few-second TTL while clients or queues may retry hours later invites double processing.

### 9.6. Failures Idempotency Alone Cannot Solve

Storing a request ID in Redis alongside stock updates **does not** pull a **SQL database**, **payment gateway**, **email service**, or **shipping provider** into the same atomic commit. When side effects cross system boundaries, use **transactional outbox/inbox** patterns, idempotency keys recognized by downstream targets, intermediate states, and reconciliation.

## 10. Distributed Locks: Only When Long Work Truly Needs Ownership

### 10.1. Acquiring a TTL Lease via SET NX PX

If only one worker should execute **a long job** at a time, you can use a temporary lock:

~~~text
SET lock:{job-42} <random-unique-token> NX PX 30000
~~~

- **NX**: create only if the key does not exist.
- **PX 30000**: 30-second lease duration.
- **Unique token**: identifies the rightful owner at verification time.
- **OK reply**: lock acquired on primary; null/nil: lock currently held elsewhere.

Never store a static string like **"locked"**. A worker must identify the lock it acquired so it never deletes a lock acquired by someone else after the old TTL expires.

### 10.2. Releasing with Token Verification

Lua example:

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: worker's token
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Never do:

~~~text
GET lockKey            -> compare token in Java
DEL lockKey            -> delete in a separate round trip
~~~

because the lock can expire and another worker can acquire it **between GET and DEL**. The script combines token check and deletion in a single operation.

Some newer Redis versions offer conditional deletion commands; in real deployments, use an equivalent mechanism verified on **your exact server version**. The check-token-and-DEL Lua pattern illustrates the core protection required.

### 10.3. Lease Renewal Must Also Check Token

Never renew blindly with `EXPIRE` on a lock key; if ownership switched, the stale worker would extend the new worker's lock. Logic needs:

~~~lua
local ttl = tonumber(ARGV[2])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid lease TTL')
end
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ttl)
end
return 0
~~~

Beyond token checks, cap maximum lease lifetime per policy. Renewals should occur only while the worker is healthy via heartbeats and timeouts; never let a wedged process renew indefinitely.

### 10.4. Fencing Tokens: Protecting Target Resources from Stale Workers

Suppose Worker A acquires a lock and pauses; the lock expires, Worker B acquires a fresh lock and writes data; then A wakes up and writes too. Even though A no longer holds the Redis lock, **unless the database checks write authority**, A can still corrupt B's data.

A **fencing token** is a monotonically increasing version/ownership number; the target resource accepts writes only with a token newer than previously recorded, rejecting writes from stale leases.

~~~mermaid
sequenceDiagram
    participant A as Worker A (fence 101)
    participant R as Redis lease
    participant B as Worker B (fence 102)
    participant D as Database/Resource
    A->>R: Acquire lease, fence=101
    Note over A: Pauses past TTL
    B->>R: Acquire new lease, fence=102
    B->>D: Write with fence=102
    D-->>B: Accepted
    A->>D: Write with fence=101
    D-->>A: Rejected (stale token)
~~~

**A random token proving lock-delete ownership is not an ordered fencing token.** Fencing requires a reliable monotonic sequence generator and **the target must verify the token within the same transaction as the write**. A single Redis counter can lose updates across asynchronous failovers, breaking monotonicity; systems needing strong safety must evaluate durable/consensus token sources.

### 10.5. When Locks Are Unnecessary

Avoid locks for:

- `INCRBY` on an independent counter.
- `SADD` of a member into a Set.
- `ZADD GT` keeping highest score.
- A short Lua script checking conditions and updating atomically.

Locks make sense when **work needs external non-Redis resources** lasting multiple seconds and requiring worker coordination, alongside heartbeats, timeouts, retries, and fencing/idempotency on side effects.

### 10.6. A Lock on a Redis Primary Is Not a Consensus Guarantee

Redis replication is typically asynchronous: if a master acknowledges **`SET NX`** yet fails before replicating, failover can leave two workers believing they simultaneously hold the lock during overlapping windows. Never treat a single-node/primary-replica lock as a linearizable distributed mutex across failovers for critical business invariants.

Multi-instance algorithms like **Redlock** carry their own assumptions and trade-offs, and do not replace target-resource fencing when strong safety is required. For strict consensus needs, evaluate consensus/transactional engines rather than defaulting to Redis TTL locks.

## 11. Redis Cluster, TTL, and Failover: Boundaries That Cannot Be Ignored

### 11.1. Atomicity Only Makes Sense Within Valid Server/Slot Scope

Every Redis key resides in one of Cluster's **16,384 hash slots**. Multi-key operations, transactions, and scripts must satisfy **same-slot** rules:

~~~text
stock:{concert-42}:available   -> slot of "concert-42"
idem:{concert-42}:requests    -> same slot
stock:{concert-43}:available  -> may be in another slot
~~~

Hash tags in braces help colocate keys needing joint updates. Never apply one shared hash tag across all tenants or concerts just to avoid `CROSSSLOT`: that funnels all traffic onto one master and still never yields cross-master atomic transactions.

If two keys sit in different slots:

- Multi-key Lua and WATCH/MULTI/EXEC across both can return **`CROSSSLOT`** or fail unsupported semantics.
- Never split into **two transactions** and call the pair a global transaction.
- Redesign keys, or use a database/distributed transaction protocol outside Redis when invariants span shards.

### 11.2. Expiration and Eviction Can Break State Machines

An entity holding a revision, stock count, or idempotency marker can:

- **Expire via TTL** between two reads or before a retry.
- **Be evicted** under `maxmemory` policy if configured.
- **Be deleted (`DEL`)** by another worker.
- **Be recreated** with an identical value belonging to a different generation (**ABA**).

For example, **`stock=5`** could belong to an old sale session, vanish, and be recreated as `5` for a new session. Plain value-comparing CAS cannot distinguish the two "generations." When safety demands it, include a **generation/epoch ID** or manage keys strictly within controlled lifecycles.

If Redis holds critical state, never enable eviction policies that silently drop keys. If Redis is solely a cache rebuildable from a database, handle cache misses properly rather than assuming a missing key means zero balance or an unprocessed request.

### 11.3. Replication and Durability Differ from Serial Execution

Redis executes commands sequentially on one primary, yet default replication is **asynchronous**. Even after a client gets a success reply, writes may not yet be confirmed by replicas or flushed to disk depending on persistence settings.

Commands like **WAIT** can wait for replicas to confirm receiving data; AOF acknowledgment features (where supported) can strengthen persistence guarantees. Still, **they do not turn Redis into a strongly consistent consensus system or make Redis–SQL transactions atomic**. Define RPO/RTO, replication/persistence, and recovery runbooks against real failover scenarios.

### 11.4. Never Pair a Redis Transaction with an External API and Call It Atomic

~~~text
MULTI
DECR inventory
EXEC
HTTP POST /charge-card
~~~

If Redis decrements inventory and `POST` fails, Redis does not auto-roll back. If `POST` succeeds yet the client times out and retries, duplicate charges can happen. The fix is an explicit **state machine**, such as:

1. Write **PENDING** status with request ID at the primary transactional source.
2. Write an outbox row in the same transaction if the source is a relational database.
3. Consumer performs the side effect with an idempotency key and records the outcome.
4. Conditionally transition to **CONFIRMED/FAILED** by version.
5. Maintain timeouts, reconciliation, and compensation jobs for stuck states.

Redis can provide caching, reservation, or coordination in this architecture, without pretending to replace full distributed transactions and reconciliation.

## 12. Java Lettuce: Optimistic Concurrency Control with WATCH

### 12.1. Prerequisites

This Java example uses Lettuce against **standalone lab Redis** at `127.0.0.1:6379` without password/TLS. Production requires secured connections, appropriate pooling/config, timeout controls, and version-pinned Lettuce dependencies.

A Redis transaction is bound to a **connection**: WATCH/MULTI/EXEC state is not Java thread-local state. **Never share a single Redis connection currently in MULTI across concurrent requests**, as commands from other requests would accidentally enter the transaction. With Lettuce, use a dedicated connection for the operation scope or a pool ensuring strict connection isolation.

### 12.2. Example: Deducting Stock with WATCH and Bounded Retries

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class WatchInventoryDemo {
    private static final String KEY = "lab:conc:java:stock";
    private static final int MAX_ATTEMPTS = 5;

    enum Outcome { RESERVED, OUT_OF_STOCK, BUSY }

    static Outcome reserveOne(RedisClient client) throws InterruptedException {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            // Dedicated connection for a single attempt. No request interleaving.
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                RedisCommands<String, String> redis = connection.sync();
                redis.watch(KEY);

                String raw = redis.get(KEY);
                if (raw == null) {
                    redis.unwatch();
                    throw new IllegalStateException("Stock not initialized");
                }

                long available;
                try {
                    available = Long.parseLong(raw);
                } catch (NumberFormatException ex) {
                    redis.unwatch();
                    throw new IllegalStateException("Invalid stock", ex);
                }
                if (available < 1) {
                    redis.unwatch();
                    return Outcome.OUT_OF_STOCK;
                }

                redis.multi();
                // Queue one atomic decrement; client uses result of EXEC.
                redis.decr(KEY);
                TransactionResult tx = redis.exec();

                // Aborted by WATCH: another operation changed the key.
                if (!tx.wasDiscarded()) {
                    // Check command responses for runtime errors in real code.
                    Long newStock = tx.get(0);
                    if (newStock < 0) {
                        throw new IllegalStateException("Invariant violated");
                    }
                    return Outcome.RESERVED;
                }
            }

            // Simple bounded backoff. Add random jitter under real load.
            Thread.sleep(10L * attempt);
        }
        return Outcome.BUSY;
    }

    public static void main(String[] args) throws InterruptedException {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try {
            try (StatefulRedisConnection<String, String> seed = client.connect()) {
                seed.sync().set(KEY, "2"); // Lab setup only.
            }
            System.out.println(reserveOne(client));
            System.out.println(reserveOne(client));
            System.out.println(reserveOne(client));
        } finally {
            client.shutdown();
        }
    }
}
~~~

With initial stock 2 and three sequential calls in the demo, expected output is **RESERVED, RESERVED, OUT_OF_STOCK**. Under concurrent processes, some attempts may abort on WATCH and retry; only requests observing sufficient stock may queue DECR.

**Important limitations of the demo:**

- This is an **optimistic concurrency example** in Redis, **not an idempotent reservation API**. If the reply is lost after EXEC, retrying the request can deduct again. In production, use request IDs and the pattern in Section 9.
- **Connection timeout at EXEC** is an uncertain state, not a confirmed WATCH abort. Never handle every exception by unconditionally retrying.
- When **EXEC returns results containing runtime errors**, inspect every reply specifically rather than treating "not discarded" as sufficient for multi-command transactions.
- Lettuce API types and overloads can vary across major versions; consult Javadoc for your exact version. The sample prioritizes demonstrating WATCH and result inspection.
- Opening/closing a connection per attempt is easy to read yet expensive. Production should use a transaction-dedicated connection pool and never share connections holding transaction state across requests.

### 12.3. Why Not Put `synchronized` on a Single Java Instance?

~~~java
public synchronized void updateStock() {
    // GET ... SET ...
}
~~~

**synchronized** only coordinates threads sharing one monitor inside **a single JVM**. When an application runs multiple replicas/pods or other workers touch Redis directly, they do not share Java monitors. Conditions and mutations on Redis state must be protected at **the Redis access boundary itself** (atomic commands, WATCH, Lua) or at the primary transactional source.

### 12.4. High Contention on a Single Hot Key

WATCH can repeatedly abort on a very hot key, especially when clients read/validate slowly before EXEC. In that case:

- Shorten the window between WATCH and EXEC.
- Prefer single atomic commands or short Lua scripts for checks executable inside Redis.
- Bound retries, add backoff/jitter, and return BUSY/HTTP 409/429 per API contract.
- Split data into multiple keys when **independent business scopes** exist; avoid sharding counters if you lose track of total availability.
- Monitor **conflict rate**, latency, timeouts, and hot-key distribution rather than blindly adding threads.

**Never increase retry counts infinitely** to mask contention. That spikes CPU, network, and latency without improving real throughput.

## 13. Redis CLI Practice: Reproducing Races, Fixing with WATCH and Lua

**Scope:** standalone lab Redis on port **6379**, using only keys prefixed **lab:conc:**. Two separate terminal windows are needed to simulate conflicts, since **WATCH/MULTI is per-connection state**. Never DEL/SET production data and never run load tests on shared Redis instances.

### Step 1 — Observe Unprotected Read-Then-Write Failure

Initialize:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

In Terminal A:

~~~bash
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

In Terminal B, before A writes:

~~~bash
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

Both can observe `1`. If both decide "ticket available" and run:

~~~bash
redis-cli -p 6379 DECR lab:conc:lab-stock
~~~

twice from A and B, the results become `0` and then **`-1`**. Each individual `DECR` remained atomic; the bug was **not keeping the `stock ≥ 1` check inside the same operation**.

Do not execute real payments or external database writes in this step. This intentionally demonstrates violating the invariant on a lab key.

### Step 2 — Simulating WATCH Across Two Connections

Reset:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

Open two **interactive `redis-cli` sessions**, each holding one connection:

~~~text
Terminal A:
    WATCH lab:conc:lab-stock
    GET lab:conc:lab-stock             -> "1"

Terminal B:
    WATCH lab:conc:lab-stock
    GET lab:conc:lab-stock             -> "1"

Terminal A:
    MULTI
    DECR lab:conc:lab-stock            -> QUEUED
    EXEC                              -> [0]

Terminal B:
    MULTI
    DECR lab:conc:lab-stock            -> QUEUED
    EXEC                              -> aborted/null
~~~

Expected outcome: **one request deducts successfully** and one aborts on WATCH. Terminal B must **start a fresh attempt** (WATCH and GET again); seeing `stock=0`, it must reject the business request and UNWATCH rather than calling DECR.

Do not run the WATCH and MULTI lines as separate `redis-cli` invocations: each CLI launch opens a separate connection and loses prior WATCH state.

### Step 3 — Same Invariant with Lua, Fewer Round Trips

Reset stock to 1:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

On lab Redis, invoke the short script:

~~~bash
redis-cli -p 6379 EVAL "local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[1]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid stock or qty') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:conc:lab-stock 1
redis-cli -p 6379 EVAL "local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[1]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid stock or qty') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:conc:lab-stock 1
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

The first `EVAL` returns **1**, the second returns **0**, and final stock is **0**. If two clients run concurrently, they execute sequentially on the primary; only one can claim the last ticket when all writers use the same script.

**Note:** the lab script assumes safe small numbers and an initialized integer String, omitting request-ID idempotency and failover recovery. Production systems must add those safeguards.

### Step 4 — Testing Idempotent Retries with Two Same-Slot Keys

Separate initialization:

~~~bash
redis-cli -p 6379 DEL "lab:conc:{demo}:stock" "lab:conc:{demo}:idem"
redis-cli -p 6379 SET "lab:conc:{demo}:stock" 3
~~~

The one-line script below is condensed to demonstrate request-ID behavior with lab-controlled inputs:

~~~bash
redis-cli -p 6379 EVAL "local p=redis.call('HGET',KEYS[2],ARGV[1]); if p then return {2,p} end; local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[2]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid input') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then redis.call('HSET',KEYS[2],ARGV[1],'DENIED'); return {0,'DENIED'} end; redis.call('DECRBY',KEYS[1],n); redis.call('HSET',KEYS[2],ARGV[1],'OK'); return {1,'OK'}" 2 "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" req-901 2
redis-cli -p 6379 EVAL "local p=redis.call('HGET',KEYS[2],ARGV[1]); if p then return {2,p} end; local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[2]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid input') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then redis.call('HSET',KEYS[2],ARGV[1],'DENIED'); return {0,'DENIED'} end; redis.call('DECRBY',KEYS[1],n); redis.call('HSET',KEYS[2],ARGV[1],'OK'); return {1,'OK'}" 2 "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" req-901 2
redis-cli -p 6379 GET "lab:conc:{demo}:stock"
redis-cli -p 6379 HGETALL "lab:conc:{demo}:idem"
~~~

First call returns **{1, OK}**, second call with the same `req-901` returns **{2, OK}**, and final stock is **1**: the duplicate request did not deduct again. Contrast this with calling `DECRBY` twice.

To test insufficient stock, invoke the script with a new request ID and `qty=2`; it returns **{0, DENIED}** and stock stays `1`. Production requires storing a payload hash alongside the result, checking key types, defining dedup expiration, and recovery procedures; this is an illustrative lab only.

### Step 5 — Testing a Lock with SET NX PX and Safe Release

~~~bash
redis-cli -p 6379 DEL "lab:conc:{demo}:lock"
redis-cli -p 6379 SET "lab:conc:{demo}:lock" token-A NX PX 30000
redis-cli -p 6379 SET "lab:conc:{demo}:lock" token-B NX PX 30000
redis-cli -p 6379 EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end; return 0" 1 "lab:conc:{demo}:lock" token-B
redis-cli -p 6379 GET "lab:conc:{demo}:lock"
redis-cli -p 6379 EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end; return 0" 1 "lab:conc:{demo}:lock" token-A
~~~

Before 30 seconds elapse:

- `SET token-A` returns `OK`.
- `SET token-B` returns null because the key already exists.
- The release script with **token-B** returns 0 without deleting A's lock.
- `GET` still sees `token-A`.
- The release script with **token-A** returns 1 and deletes the lock.

If the TTL expires during the test, results will differ—which is part of understanding leases. Fixed lab tokens aid observation; production must generate unique unpredictable tokens per acquisition.

### Step 6 — Cleaning Up Only Lab Data

~~~bash
redis-cli -p 6379 DEL lab:conc:lab-stock "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" "lab:conc:{demo}:lock"
redis-cli -p 6379 DEL lab:conc:views lab:conc:stats lab:conc:claim:order-42 lab:conc:members lab:conc:user:42 lab:conc:highscore lab:conc:string lab:conc:counter lab:conc:other
redis-cli -p 6379 DEL lab:conc:java:stock
~~~

Only `DEL` keys you created for the lab. Never use `FLUSHDB` or `FLUSHALL` to clean up an exercise. Never expect example commands to succeed verbatim on a multi-slot Redis Cluster or read-only Redis; use an appropriate environment.

## 14. Concurrency Testing, Failure Injection, and Monitoring

### 14.1. Sequential Tests Are Never Enough

A test sending 10 booking requests **sequentially** does not prove safety when 10 requests **run concurrently**. Include test suites for:

| Test Suite | Data / Operations | Invariant to Verify |
| --- | --- | --- |
| Stock contention | 100 requests, initial stock 10, qty=1 each | **At most 10 succeed** and stock is non-negative |
| Same request ID | 20 concurrent requests sharing one ID | Deduction happens at most once |
| Distinct request IDs | 20 valid requests with distinct IDs | Each ID handled independently up to stock limit |
| WATCH conflict | Two clients read same revision then write | One commits; other aborts/retries or reports conflict |
| Payload reuse | One request ID attached to two payloads | Reject ID reuse rather than returning stale answer |
| Timeout after EXEC/EVAL | Client loses reply though server may have committed | Retry checks request ID, never deducts twice |
| Redis key expiry | Stock/marker expires mid-operation | Never silently treat missing key as "unprocessed" |
| Eviction/failover | Write succeeds then primary dies | Reconciliation flow and defined RPO exist |
| Lock lease expiry | Worker A stalls, B acquires new lock | Target resource rejects writes with stale fencing token |
| Redis Cluster | Same-slot and cross-slot multi-key ops | Same-slot works; cross-slot blocked/handled per architecture |

In testing, use a lab environment and generate **unique request IDs** for distinct requests while reusing the same ID for retries. Collect **HTTP responses**, **final stock**, **count of committed operation IDs**, and **error logs**; counting 200 responses alone does not verify side effects.

### 14.2. Randomizing Interleaving to Expose Races

Races appear when two requests happen to interleave closely. To increase detection:

1. Start multiple workers simultaneously using a barrier in test code.
2. In an intentionally broken version, inject delay between GET and SET to expose lost updates.
3. Run the correct WATCH/Lua implementation on the same workload and verify invariants.
4. Vary initial stock, quantities, `stock=0`, and repeated request IDs.
5. Test under load, simulated Redis timeouts, and worker cancellations/restarts.

Never add artificial sleeps inside production Lua scripts to "increase safety"; slow scripts stall Redis. Interleaving amplification belongs strictly in **client-side test harnesses**.

### 14.3. Key Metrics

| Metric | Meaning |
| --- | --- |
| **CAS abort/conflict rate** | How often WATCH is invalidated; detects hot keys or high contention |
| **Transaction/Script latency p50/p95/p99** | Latency and server pressure from EXEC/EVAL |
| **Retry count / max-attempt failures** | Effort spent on contention |
| **Idempotency duplicate-hit rate** | Frequency of resent request IDs |
| **Unknown-outcome count** | Timeouts at ambiguous commit points needing reconciliation |
| **Failed invariant checks** | Negative stock, invalid revision, or double booking; must alert |
| **Lock acquisition failure** | Lock contention or poorly sized TTLs |
| **Lock lease age / renewal failure** | Risk of locks expiring while workers remain active |
| **Fencing reject count** | Target resource catching stale lock owners writing |
| **Redis OOM/eviction/reconnect** | Risk of state loss and synchronization failures |
| **Replica lag / failover events** | Lost-update exposure during infrastructure outages |

Inspect Redis with:

~~~bash
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO replication
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 TYPE lab:conc:lab-stock
redis-cli -p 6379 PTTL "lab:conc:{demo}:lock"
~~~

**SLOWLOG** records server-side execution time per config, excluding client network or connection-pool wait times. Applications must combine telemetry across Java, Redis, target databases, and messaging systems to separate contention from infrastructure faults.

### 14.4. Classifying Errors Accurately

| Signal | Interpretation | Usually Appropriate Action |
| --- | --- | --- |
| **EXEC aborts due to WATCH** | WATCHed data changed | Bounded retry with fresh state read |
| **Script returns 0 = OUT_OF_STOCK** | Invariant denied a valid request | Return business outcome; **do not** blindly retry |
| **Idempotency record exists** | Request already received previously | Verify payload hash; return stored result |
| **EXEC/EVAL returns Redis error** | Syntax, data, OOM, or permission failure | Investigate; side effects may remain before runtime error |
| **Timeout after sending write** | Unknown whether commit occurred | Indeterminate state; check marker / source of truth |
| **CROSSSLOT** | Multi-key data spans slots in Cluster | Fix key model or change architecture |
| **READONLY/MOVED/ASK** | Primary endpoint/route changed | Cluster-aware client and topology refresh |
| **Lock token mismatch** | Client no longer owns the lease | Do not DEL/renew/write resource as valid owner |
| **TTL key vanished unexpectedly** | Key expired/evicted/deleted | Fall back to source of truth; never reuse stale revision |

An HTTP endpoint should distinguish **409 Conflict** (state changed or conflicting request), **out of stock** (business rejection using 409/422 per contract), **429/503** (busy/unavailable), and **unknown outcome** requiring status polling. Never return "success" merely because Redis accepted a command; never return "confirmed failure" when unsure whether the write committed.

## 15. Design Checklist and Self-Check Questions

### 15.1. Pre-Production Checklist

| Question | What Must Be Proven |
| --- | --- |
| Which invariants must always hold? | Stated as concrete assertions and automated tests |
| Can one Redis command solve it? | Prefer `INCRBY`, `HINCRBY`, `SADD`, `ZADD GT`, or `SET NX` with right semantics |
| Is there a read-modify-write? | Guarded by WATCH or atomic Lua/Function check-and-write |
| Are multiple keys updated together? | Verified same primary/slot and `CROSSSLOT` behavior |
| Are writes sent outside Redis? | Idempotency, outbox/inbox, or matching transaction/compensation |
| Can requests be retried? | Stable request ID, payload verification, sufficient retention |
| Can EXEC/EVAL time out? | Explicit **unknown outcome** path; no blind write retries |
| Do keys have TTL/eviction? | Generation IDs, coverage, rebuild; never silently treat misses as valid state |
| Are temporary locks used? | Unique token for delete/renew, sensible TTL, fencing at target if needed |
| Must failovers be handled? | Defined RPO/RTO, persistence/replication, reconciliation plan |
| Using Redis Cluster? | Transaction/script keys satisfy slot constraints |
| High contention? | Retry budget, jitter/backoff, telemetry, in-flight limits |
| Does Java client share connections? | Never interleave WATCH/MULTI/EXEC across requests |
| Are there real concurrency tests? | Verify final data state and all side effects, not just HTTP status |

### 15.2. Dangerous Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Redis is single-threaded so GET then SET is always safe." | Only **each individual command** is atomic; other requests interleave between GET and SET. |
| "DECR is atomic so stock can never go negative." | DECR can turn negative; keeping `stock ≥ 0` needs an atomic condition check. |
| "MULTI can GET and IF right inside the transaction." | GET returns QUEUED before EXEC; Java-style branching does not run inside MULTI. |
| "If EXEC errors, everything rolls back." | Runtime errors can leave other commands executed. |
| "WATCH locks the key for one client." | WATCH is optimistic control; it does not block other clients from modifying the key. |
| "WATCH tracks individual Hash fields." | WATCH tracks the **Redis key**. |
| "If a Lua script errors, prior commands roll back." | Redis does not automatically undo completed writes before a script error. |
| "A Redis script can call SQL in one shared transaction." | Redis Lua/Functions do not create atomic commits with external databases. |
| "A timeout means Redis definitely did not write." | The reply can be lost after the write succeeded. |
| "INCR being atomic prevents duplicate retries." | Retrying the same request can increment a second time; idempotency is required. |
| "SET NX PX solves all distributed problems." | Must handle token checks, lease expiration, failover, and resource fencing/idempotency. |
| "As long as a Redis lock exists, an old worker can't write SQL." | A stale worker can resume after lease expiry unless DB checks authority. |
| "Two keys in different slots can MULTI together." | Redis Cluster enforces slot rules for multi-key atomic operations. |
| "WAIT always guarantees zero write loss and no split brain." | Replica acks do not equal consensus or absolute durability. |
| "Aborted CAS must retry forever." | Retries must be bounded and distinguish conflicts from unknown outcomes. |

### 15.3. Self-Check Questions

1. Why can two requests calling **GET stock** then **DECR stock** violate `stock ≥ 0` even though `DECR` is atomic?
2. To increment a counter from 10 to 12 across two concurrent requests, which command is simpler than `GET + SET`?
3. If a Hash has independent **name** and **city** fields, why does calling `HSET` on only the changed field reduce lost updates?
4. Does **MULTI/EXEC** automatically roll back when a command returns `WRONGTYPE` at runtime?
5. How does **WATCH** differ from a traditional mutex/lock? Does WATCH track keys or fields?
6. Two clients WATCH the same key and both read `stock=1`. Client A runs `EXEC` first to decrement to 0; what happens when Client B runs `EXEC`?
7. Which race does a Lua script checking `GET stock` and calling `DECRBY` in one execution prevent?
8. If a Lua script succeeds on `DECRBY` and then errors on `HSET` for the idempotency marker, does Redis automatically restore stock?
9. Request **req-901** succeeds, yet the client times out and retries; why must the request-ID record persist long enough?
10. Two requests share **the same ID yet have different quantities**; what should the application do?
11. Why is **`SET lock NX PX`** insufficient for a worker whose side effects may outlive the TTL?
12. How do a random token for lock-owner deletion and a **monotonically increasing fencing token** differ?
13. If stock and an idempotency Hash are updated by one script in Redis Cluster, what constraint must they satisfy?
14. Why can an expiring and recreated key cause ABA even if the new value equals the old value?
15. What is the difference between a confirmed WATCH abort and a **network timeout after EXEC**?
16. When should you use a source-of-truth database with an outbox instead of trying to fit the entire workflow inside a Redis transaction?

### 15.4. Suggested Answers

1. The condition check is not atomic with `DECR`; both requests can observe `stock=1`.
2. **`INCR`** or **`INCRBY`** on a single key.
3. Avoids sending stale snapshots of unmodified fields to overwrite another worker's updates.
4. No; other commands can still execute.
5. WATCH does not lock; it aborts EXEC if the key changed; tracks by key.
6. B's EXEC aborts; B must re-read and re-evaluate the condition.
7. Eliminates the check-then-act / TOCTOU window between `GET` and `DECRBY`.
8. No; requires pre-validation, error monitoring, and reconciliation.
9. If the record expires early, retries look like fresh requests and deduct again.
10. Reject reusing an idempotency key with a different payload.
11. A stalled worker can resume after TTL expiry; target resources need idempotency/fencing.
12. Random tokens identify the lease owner; ordered fencing lets resources reject stale owners.
13. Keys must share the same hash slot; proper hash tags can arrange this.
14. Value-only CAS cannot detect that the key generation changed in between.
15. Abort confirms the transaction did not run; timeout may happen after commit.
16. When coordinating payments, databases, external APIs, or requiring durable cross-system commits/rollbacks.

### 15.5. Design Exercise

Design an endpoint **POST /tickets/reservations** accepting **concertId**, **requestId**, **quantity**, and caller principal. Invariants: stock stays non-negative; identical requestId/payload issues tickets at most once; identical requestId with different payload is rejected; timed-out requests must have a status-lookup path.

Specify:

1. Redis keys and hash tags for inventory/idempotency if operations must be atomic within one Cluster slot.
2. How quantity and payload are validated before writing.
3. Distinct outcomes **RESERVED**, **OUT_OF_STOCK**, **DUPLICATE**, **INVALID_REQUEST**, **UNKNOWN_OUTCOME**.
4. Retention period of idempotency markers relative to actual retry windows.
5. Reconciliation flow on primary failover or when bookings also write SQL / external payments.
6. Test suite of 100 parallel requests at `stock=10`, mixing duplicate and distinct request IDs.

If Redis holds only transient serving data, state how to **rebuild** from the authoritative database. If Redis holds primary state, state the durability config and acceptable data-loss bounds; never claim "absolute safety" merely because Lua returned success.

**Conclusion:** Safe Redis design under concurrency begins with **business invariants** and **the right atomicity boundaries**. Prefer built-in single commands when sufficient; use WATCH/MULTI/EXEC or Lua/Functions for conditional read-modify-write; pair with idempotency against retries and fencing when locks guard long-lived external resources. Above all, treat **primary atomicity**, **failover durability**, and **cross-system consistency** as three distinct problems to solve independently, while measuring contention, confirming outcomes after timeouts, and testing with genuinely concurrent workers.
