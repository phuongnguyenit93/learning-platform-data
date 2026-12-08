# Choosing Pipelining, Multi-Element Commands, or Scripts in Redis

A Java application may call Redis dozens to thousands of times in a single request or background job: fetching details of many products, writing fields of a Hash, adding bulk members to a Set, updating caches, or checking stock before deducting a quantity. Those tasks all involve **multiple pieces of data**, yet not every multi-item task calls for **pipelining**.

Redis offers three distinct optimization paths:

1. **Multi-element/multi-key commands:** use a single Redis command that natively accepts multiple keys, fields, or members, such as `MGET`, `MSET`, `HMGET`, `HSET`, `SADD`, `ZADD`, or `LPUSH`.
2. **Pipelining:** send multiple independent commands over one or more connections without awaiting each reply, cutting network round trips and raising throughput, while **not turning multiple commands into an atomic transaction**.
3. **Lua scripts or Redis Functions:** push check–decide–write logic into Redis to execute in one call, useful when operations depend on intermediate results and must run **without other clients interleaving during execution**.

These three techniques solve different bottlenecks. Picking the wrong one can add complexity while staying slow, or introduce concurrency bugs: pipelining `GET → check → SET` still does not guard the condition; using `MGET` across hash slots in Redis Cluster can fail; and an overly long script can tie up Redis, forcing other clients to wait.

This lesson belongs to the **Pipelining and Client-Side Caching** chapter of the Redis module. It ties together Strings, Hashes, Sets, Sorted Sets, Streams, key design, TTLs, caching, transactions, Redis Cluster, Java Lettuce, and performance observation. The main goal is building **a selection rule based on independence, atomicity, latency, batch size, and resource limits**, rather than merely memorizing command syntax.

> **Scope:** CLI examples use the `demo:choice:` namespace on a lab Redis. Never run writes/deletes or benchmarks on a shared instance without assessing load. In Redis Cluster, multi-key commands and multi-key scripts have hash-slot constraints; Java library fan-out or pipelining capabilities depend on the driver version.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **reducing round trips**, **reducing command count**, **reducing response payload size**, and **guaranteeing atomic updates**.
- Prefer multi-element Redis commands when they already express the business intent cleanly, e.g., `MGET` instead of many `GET`s, or multi-field `HSET` instead of separate `HSET`s.
- Explain why pipelining increases throughput yet does not guarantee non-interleaving, rollback, or error-free execution across commands.
- Use a short Lua script when logic needs **atomic read–check–update**, and recognize when `WATCH`/`MULTI` or single commands are better.
- Compare the network, CPU, RAM, reply size, and retry-risk trade-offs across the three techniques.
- Handle ordered responses, per-command errors, timeouts, and unknown execution outcomes properly.
- Design pipelines with **bounded batch sizes**, in-flight caps, and backpressure to avoid exhausting Redis or Java memory.
- Understand same-hash-slot constraints for `MGET`/`MSET` and multi-key scripts, and how Cluster clients route pipelines.
- Distinguish pipelining from **client-side caching** and `CLIENT TRACKING`-based invalidation.
- Implement a Java Lettuce example and plan benchmarks capturing p95/p99, throughput, memory, and error rates.

## 2. Three Ways to Organize the Work: From the Redis Server's Perspective

Suppose a service needs to read 100 independent String keys:

```text
GET product:1
GET product:2
...
GET product:100
```

There are three ways to think about it:

- **One multi-key command:** `MGET product:1 ... product:100`. Redis executes **one command** and returns an array of values in key order. Fits when keys are compatible and within the command's execution scope.
- **A 100-command pipeline:** sends 100 `GET`s without waiting for each reply. Redis still executes **100 commands**, while the client avoids paying a network round-trip wait after every command.
- **A script calling 100 GETs:** possible, yet it merely wraps 100 `GET`s inside Redis logic. Without a required atomic condition, a script adds complexity, can hold the server busy longer, and is not necessarily better than `MGET`.

```mermaid
flowchart TD
    Start["Need multiple Redis operations"] --> Depends{"Does one operation depend on<br/>the previous operation's result?"}
    Depends -->|"Yes, need atomic check-then-write"| Script["Short script / Function<br/>or WATCH + MULTI"]
    Depends -->|"No"| Native{"Does Redis have one multi-element<br/>command expressing the exact work?"}
    Native -->|"Yes"| Multi["Prefer MGET, HMGET, MSET,<br/>HSET, SADD, ZADD..."]
    Native -->|"No"| Pipe["Pipeline independent commands<br/>in bounded batches"]
    Multi --> Measure["Measure latency, throughput,<br/>RAM, and errors"]
    Pipe --> Measure
    Script --> Measure
```

Another key question: **must multiple commands observe a synchronized state together?** If yes, pipelining alone usually isn't enough; examine atomic commands, `MULTI/EXEC`, or scripts. If not, do not pay transactional complexity just to save round trips.

### 2.1. Short Decision Table

| Criterion | Multi-Element Command | Pipeline | Lua Script / Function |
| --- | --- | --- | --- |
| Commands executed by Redis | Usually **1** | Still **N** | One script call, executing multiple internal commands |
| Cuts client round trips | **Yes** | **Yes** | **Yes** |
| Combines into an atomic unit | **Yes**, per command semantics | **Not automatically** | **Yes** regarding script execution order |
| Branches on read result within same trip | Only if natively supported | **No** | **Yes** |
| Auto-rolls back when a later step errors | Not a general concept of all commands | **No** | **No** rollback of already-executed side effects |
| Can return separate results per task | Command-dependent, e.g., `MGET` | **Yes**, one reply per command | Script defines its own response |
| Development overhead | Usually low | Moderate: manage batches, futures, errors | Higher: versioning, testing, runtime, timeouts |
| Cluster constraints | Multi-**key** commands must fit slot rules | Client can route by node; creates no transaction | Script declares `KEYS` and obeys slots |
| Oversized batch risks | Large response/payload | Queues, output buffers, in-flight memory | Long scripts stall the server |

`MULTI/EXEC` sits outside the main three options with its own niche: **multiple commands queued and `EXEC`uted without other clients interleaving**, though still without general runtime rollback. You can combine `MULTI/EXEC` with pipelining when the client supports it.

## 3. Network Latency: Optimizing Round Trips Differs from Optimizing CPU

Notation:

- `N`: number of commands the application must run.
- `RTT`: round-trip time between client and Redis.
- `S`: total time Redis spends processing commands.
- `T_ser`: time spent serializing/deserializing, framing, and handling bytes.
- `T_wait`: time spent queueing or waiting for resources.

In a **simple intuitive model**, if a client sends each command and waits for its result before sending the next:

\[
T_{\mathrm{sequential}} \approx N \times RTT + S + T_{\mathrm{ser}} + T_{\mathrm{wait}}
\]

With a pipeline sending a batch without awaiting each individual reply:

\[
T_{\mathrm{pipeline}} \approx RTT_{\mathrm{batch}} + S + T_{\mathrm{ser}} + T_{\mathrm{wait}}
\]

This is an approximation, **not a latency guarantee**. Large payloads, socket buffers, flush frequency, TCP congestion, server CPU, blocking commands, and batch size all affect real numbers.

Illustrative example:

- 50 independent `GET`s, average RTT 3 ms.
- Waiting per `GET` incurs roughly `50 × 3 = 150 ms` in network round-trip overhead alone.
- With a pipeline, the client cuts repeated round-trip waits; **Redis still executes 50 GETs** and still returns 50 replies.
- `MGET` can further trim parser/dispatch overhead across commands and return one array reply, provided same-slot rules and payload size checks pass.

### 3.1. Throughput, Latency, and Server Load Are Three Different Measures

- **Throughput:** operations completed per second, usually ops/s.
- **Latency:** elapsed time from when the client submits a logical request until completion, focusing on p50, p95, and p99.
- **CPU/server work:** command count, operation types, elements scanned/returned, and Redis-side serialization cost.

A very deep pipeline can push **throughput up** while pushing **p99 latency up** due to queueing. An `MGET` of 1 million keys can likewise generate an enormous response despite being just one command.

**Optimize for business SLAs, not just the prettiest ops/s chart.**

## 4. Prefer Multi-Element Redis Commands When Semantics Match

Redis includes many commands supporting multiple keys, fields, or members. Often the best choice is neither pipelining nor Lua, but **using the right built-in command**.

### 4.1. String: `MGET` Instead of Many `GET`s

```bash
redis-cli MSET demo:choice:product:a "A" \
               demo:choice:product:b "B" \
               demo:choice:product:c "C"

redis-cli MGET demo:choice:product:a \
               demo:choice:product:missing \
               demo:choice:product:c
```

Results arrive in **exact input key order**:

```text
1) "A"
2) (nil)
3) "C"
```

Key points to remember:

- `MGET` returns **one slot per key**; missing keys return null.
- Keys holding non-String types can also appear as null in `MGET` output rather than failing the entire command per Redis semantics; the app must distinguish if schema integrity matters.
- `MGET` is a single command on the target node, so other clients' commands cannot interleave **mid-execution**.
- In Redis Cluster, a native multi-key `MGET` requires **same hash slot**. Some Cluster clients split requests into per-node commands automatically, which no longer provides a global atomic snapshot.

A screen needing 20 keys can use `MGET`; a job needing 1 million keys must **chunk into batches**, because the result array itself can become a bottleneck.

### 4.2. `MSET` and `MSETNX`: Command-Level Atomicity

```bash
redis-cli MSET demo:choice:stock:a 10 demo:choice:stock:b 20
redis-cli MGET demo:choice:stock:a demo:choice:stock:b
```

On standalone, `MSET` updates multiple String keys in **one atomic command**. That is a business-level difference from a pipeline of `SET`s, where other clients can observe intermediate states between individual commands.

With `MSETNX`:

```bash
redis-cli MSETNX demo:choice:new:a first demo:choice:new:b second
redis-cli MSETNX demo:choice:new:a changed demo:choice:new:c third
```

Running first on non-existent keys returns `1` and creates both keys. The second call sees `demo:choice:new:a` already exists, returns `0`, and **writes none of the keys** in that second call. `MSETNX` has **all-or-none semantics for non-existence** within the command scope; it does not support arbitrary conditions like "stock is at least 5".

**TTL:** `MSET` overwrites String values and clears prior key TTLs just like standard `SET`. If TTLs must be preserved or set, design the write path accordingly; pipelining `SET` then `EXPIRE` **does not** combine them into one atomic command. When each String needs a TTL, `SET key value EX seconds` is a good single-command option.

### 4.3. Hash: Multi-Field `HMGET` and `HSET`

```bash
redis-cli HSET demo:choice:user:42 name "Linh" tier "gold" points 120
redis-cli HMGET demo:choice:user:42 name points unknown
redis-cli HGETALL demo:choice:user:42
```

- `HSET` accepts multiple field/value pairs **within the same Hash key**, returning the count of **newly added** fields (not fields whose existing values changed).
- `HMGET` fetches **requested fields**, preserving order and returning null for missing fields.
- `HGETALL` fetches every field, risking heavy RAM/network usage on huge Hashes.
- In Redis Cluster, a single Hash key resides in one slot; operating on multiple **fields of one key** avoids the cross-slot constraints of `MGET`.

If you need 5 fields from a 10,000-field Hash, `HMGET` usually expresses the task better than pipelining 5 `HGET`s or calling `HGETALL` and filtering in Java.

### 4.4. Set, Sorted Set, and List: Adding Multiple Members in One Command

```bash
redis-cli SADD demo:choice:tags backend redis java
redis-cli ZADD demo:choice:rank 100 user:1 90 user:2 110 user:3
redis-cli RPUSH demo:choice:events first second third
redis-cli LPUSH demo:choice:events newest another
```

- `SADD` accepts multiple members, **deduplicating** per Set semantics.
- `ZADD` accepts multiple score/member pairs; existing members are updated rather than duplicated.
- `RPUSH` with multiple values preserves left-to-right append order matching input order.
- `LPUSH` pushes values onto the **head of the List** one by one: with multiple values, order viewed from the head **reverses** relative to argument order.
- Operations inside **one command** are command-atomic; no need for a script just to add three members when the native command supports it.

If business logic needs to "add a member to Set A, remove a member from Set B, and update Hash C", one `SADD` isn't enough because those are **three separate operations**; look at transactions/scripts.

### 4.5. Deleting Multiple Keys: `DEL` and `UNLINK`

```bash
redis-cli DEL demo:choice:product:a demo:choice:product:b
redis-cli UNLINK demo:choice:product:c demo:choice:new:b
```

- `DEL` removes keys from the keyspace; for large data structures, memory reclamation can make the command expensive.
- `UNLINK` detaches keys from the keyspace on the main thread and performs **asynchronous memory reclamation**, reducing blocking time compared to synchronous freeing.
- `UNLINK` **does not** immediately drop overall Redis `MEMORY USAGE`/RSS; reclamation takes time in the background.
- Multi-key `DEL`/`UNLINK` in Cluster also obey multi-key slot constraints; never assume one command can delete arbitrary keys across different slots.

**In short:** when a single command captures the exact intent, evaluate it before designing a pipeline or Lua script.

## 5. What Is Pipelining Really?

Without pipelining (sequential reply waiting):

```text
Client                     Redis
  | ---- GET a -----------> |
  | <--- value(a) --------- |
  | ---- GET b -----------> |
  | <--- value(b) --------- |
  | ---- GET c -----------> |
  | <--- value(c) --------- |
```

With pipelining (sending a group without awaiting each reply):

```text
Client                     Redis
  | ---- GET a -----------> |
  | ---- GET b -----------> |
  | ---- GET c -----------> |
  | <--- value(a) --------- |
  | <--- value(b) --------- |
  | <--- value(c) --------- |
```

Redis **still executes three commands** and sends three replies. Pipelining primarily leverages **network batching**, rather than merging three commands into one server command.

### 5.1. Properties to Understand

1. Within a single connection, commands are sent in order and corresponding responses arrive in that connection's command order.
2. You do not have to wait for the previous command's response before emitting the next.
3. Choose independent commands; you cannot use an unreceived `GET` result in Java to decide a `SET` inside the same pipeline pass.
4. There is no automatic guarantee preventing other clients' commands from executing **between commands** of the pipeline.
5. A command with wrong type/arguments can return an error while other commands succeed.
6. Server and client can accumulate queued commands, pending futures, and **output buffers**; bound batch size and in-flight counts.

### 5.2. How Does Pipelining Help with Mixed Independent Commands?

A single request might need:

```text
GET demo:choice:profile:42
SCARD demo:choice:followers:42
ZREVRANK demo:choice:rank user:42
TTL demo:choice:session:42
```

No single general-purpose command performs these four distinct queries. When results are **independent** and within connection/node scope, pipelining reduces round-trip waits while keeping separate replies per command.

There is no need to write a script solely to bundle four independent reads unless you need an atomic snapshot or face another strict constraint.

### 5.3. Pipelining Has No Implicit Locks or Transactions

Common mistake:

```text
Pipeline:
  GET balance
  DECRBY balance 10
```

Even in the same pipeline, `DECRBY` does not depend on the `GET` value inside Redis. Another client can change `balance`; pipelining does not enforce "only deduct if balance is sufficient".

It can even push `balance` negative when funds are insufficient. That is a **concurrency semantics** problem, not an RTT problem.

## 6. When Pipelining Is Unsuitable Despite Having Many Commands

At least five cases demand careful thought:

### 6.1. Each Command Needs the Previous Command's Result

Example:

```text
GET stock:item:42
if stock >= 2: DECRBY stock:item:42 2
```

The client does not know whether to send `DECRBY` until `GET` returns. Sending both concurrently in a pipeline bypasses the check altogether.

Options:

- `WATCH` + read value + `MULTI/EXEC`, retrying on conflict.
- A short Lua/Redis Function performing check-and-deduct inside Redis.
- A single conditional command if Redis provides the exact behavior needed.

### 6.2. A Group of Writes Must Expose No Intermediate State

Example requirement:

```text
LPUSH recent:42 event
LTRIM recent:42 0 99
```

Pipelining speeds up the network trip, yet a concurrent reader can observe the List exceeding 100 items between the two commands. If readers must never see intermediate states, use `MULTI/EXEC` or a short script.

### 6.3. A Single Command Can Already Do the Whole Job

`MGET` usually beats pipelining dozens of `GET`s within a valid key scope because it reduces both round trips and the number of commands the server must parse/dispatch.

However, that **does not** mean `MGET` always wins in every case: huge key sets, cross-slot keys, or massive reply payloads can make chunked batching perform better.

### 6.4. Oversized Batches Create RAM Pressure

A pipeline of 500,000 `GET`s can cause:

- The client to allocate hundreds of thousands of futures/objects holding requests and responses.
- Redis to grow large output buffers while the client hasn't drained all replies.
- Massive network payloads, triggering backpressure or client timeouts.
- Heavy commands causing head-of-line blocking for other commands.

Split pipelines into bounded batches, capping bytes and outstanding requests.

### 6.5. Non-Idempotent Retry Risk

`INCR`, `LPUSH`, and `ZINCRBY` are examples that are **not idempotent** if repeated blindly.

After a client sends a pipeline and loses connection, some commands may have executed, some may not, and responses are gone. Retrying the entire pipeline can create **duplicate effects**. You need an idempotency key/transaction ID, reconciliation, or an appropriate command design.

## 7. Lua Scripts and Redis Functions: Preferred When Logic Needs Atomicity

Lua scripts run inside Redis and can execute multiple commands, inspect results, and branch accordingly. This is where pipelining cannot substitute.

### 7.1. Example: Deduct Stock Only If Sufficient

Assume a String key stores a non-negative integer stock. Requirement: deduct `qty` only if current stock suffices, never allowing negative stock under concurrent orders.

```lua
local stockKey = KEYS[1]
local qty = tonumber(ARGV[1])

-- Validate input before causing any side effect.
if not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', stockKey)
if raw == false then
    return -1  -- stock key not created yet
end

local current = tonumber(raw)
if not current or current < 0 or current ~= math.floor(current) then
    return redis.error_reply('INVALID_STOCK')
end

if current < qty then
    return 0  -- insufficient stock; do not deduct
end

redis.call('DECRBY', stockKey, qty)
return 1      -- reservation succeeded
```

**Result contract:**

| Value | Meaning |
| --- | --- |
| `1` | Stock deducted successfully |
| `0` | Insufficient stock; unchanged |
| `-1` | Stock key does not exist |
| Error reply | Invalid input or data type |

`GET` and `DECRBY` run in the same script, **with no other client able to interleave between check and update**. Pipelining `GET` then `DECRBY` cannot achieve this atomic condition.

### 7.2. Testing the Script on a Lab Redis

First:

```bash
redis-cli SET demo:choice:stock:item42 2
```

Send the short script directly via `EVAL`:

```bash
redis-cli EVAL "local q=tonumber(ARGV[1]); if not q or q<1 or q~=math.floor(q) then return redis.error_reply('INVALID_QUANTITY') end; local raw=redis.call('GET',KEYS[1]); if raw==false then return -1 end; local n=tonumber(raw); if not n or n<0 or n~=math.floor(n) then return redis.error_reply('INVALID_STOCK') end; if n<q then return 0 end; redis.call('DECRBY',KEYS[1],q); return 1" 1 demo:choice:stock:item42 1

redis-cli GET demo:choice:stock:item42
```

With no other writers, `EVAL` returns `1` and remaining stock is `1`. Running `EVAL` a second time with `qty=2` returns `0` and stock stays `1`.

**This is only a stock-check example.** It lacks per-order-ID idempotency, reservation expiration, order rollback, or side effects in external databases.

### 7.3. Scripts Do Not Roll Back Side Effects on Runtime Errors

Redis guarantees a script **runs without interleaving from other clients** on the executing node, yet provides no general rollback if a script already wrote before hitting an error.

Bad example:

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('LPUSH', KEYS[2], ARGV[1])  -- Can hit WRONGTYPE
return 1
```

If `DECRBY` succeeds and `LPUSH` errors because `KEYS[2]` is a String, the deducted stock remains mutated. Validate inputs before writing, enforce schema consistency, and build idempotent recovery. Never equate "atomic script" with SQL rollback.

### 7.4. Redis Functions Change Code Lifecycle, Not Execution Semantics

On Redis versions supporting Functions (Redis 7.0+), `FUNCTION LOAD` and `FCALL` deploy server-managed Lua logic. This helps when multiple services invoke the same domain logic and need centralized code/version management.

However, a Function:

- Remains subject to Redis execution rules, RESP types, ACLs, and concurrency behavior.
- Does not turn external mutations into distributed transactions.
- Does not auto-roll back mutations made prior to a runtime error.
- Still requires tests and an upgrade/rollback plan for function code.

Simple `EVAL` suffices for labs; Functions fit better when managing multiple stable, versioned server routines in production.

## 8. Pipeline, MULTI/EXEC, WATCH, and Lua: Four Distinct Semantics

| Tool | Goal | Primary Guarantee | Does Not Automatically Guarantee |
| --- | --- | --- | --- |
| **Multi-element single command** | One operation across elements/keys | Command-level atomicity | Arbitrary business conditions, any key combination |
| **Pipeline** | Reduce RTT waits across commands | Preserves per-command replies in send order | Non-interleaving, rollback, CAS |
| **MULTI/EXEC** | Group commands into an uninterrupted execution block | Runs queued commands sequentially inside EXEC | Runtime-error rollback, reading intermediate results to branch |
| **WATCH + MULTI/EXEC** | Optimistic concurrency for read–modify–write | Aborts EXEC when WATCHed keys change per Redis rules | Low conflict rates, guaranteed success under unbounded retries |
| **Lua/Function** | Check–compute–write inside Redis | Executes short logic without other clients interleaving | SQL-style rollback, exactly-once external side effects |

### 8.1. MULTI/EXEC Can Combine with Pipelining

`MULTI` and `EXEC` establish an **execution-schedule atomicity boundary**. Clients can pipeline `MULTI`, inner commands, and `EXEC` on the same connection to save round trips, provided the library maps responses cleanly.

```text
MULTI
LPUSH recent:42 event
LTRIM recent:42 0 99
EXEC
```

In this pipeline, commands between `MULTI` and `EXEC` receive `QUEUED`, while `EXEC` returns **the array of execution results**. Never mistake `QUEUED` for a successful mutation.

### 8.2. WATCH Is Not "Pipeline Everything and Forget"

`WATCH` runs **before MULTI**, and the client must read data and decide subsequent commands. Because it must await and inspect the read result, you cannot naively stuff `WATCH, GET, Java check, MULTI, EXEC` into a single pipeline with no decision point in between.

Lua/Functions avoid extra read–retry round trips for short checks, though script duration and code deployment costs must be weighed.

## 9. Decision Scenario 1: Warming Cache for Multiple Products

**Requirement:** An endpoint needs cached content for 20 product IDs.

### If Each Product Is a String Key Within a Valid Scope

```text
MGET product:{catalog}:1 product:{catalog}:2 ... product:{catalog}:20
```

When keys share `{catalog}`, they map to the same slot in Redis Cluster. Yet **sharing a tag solely to enable MGET** concentrates data onto one shard; never cram an entire massive catalog into one slot if horizontal scaling is needed.

### If Keys Are Spread Across Slots

- A Cluster-aware client can split `GET`s per node or provide client-side fan-out in a multi-key API, depending on the library.
- You can run **per-node pipelines** or async fan-out with bounded concurrency.
- Never issue one native Redis `MGET` across keys in different slots expecting Cluster to execute a cross-node transaction.

### If Data Already Lives Grouped in a Hash

```bash
redis-cli HSET demo:choice:catalog:small p1 "item-1" p2 "item-2" p3 "item-3"
redis-cli HMGET demo:choice:catalog:small p1 p3
```

`HMGET` is a single command reading multiple fields of one key. Still, packing all products into one giant Hash risks hot keys and prevents per-product TTLs. Choose based on real key lifecycles and access patterns.

**Conclusion:** Prefer bulk commands **within the natural boundaries of the data**, rather than redesigning the entire keyspace just to save a few RTTs.

## 10. Decision Scenario 2: Multiple Independent Reads of Different Types

**Requirement:** Render a user profile page:

- `GET` cached display name.
- `SCARD` follower count.
- `ZSCORE` current points.
- `TTL` login session.
- `HGET` membership tier in Hash.

No single Redis command performs all five heterogeneous queries. Because they are independent, use pipelining/futures:

```text
queue GET profile:user42
queue SCARD followers:user42
queue ZSCORE leaderboard user42
queue TTL session:user42
queue HGET metadata:user42 tier
flush / await responses
```

Two caveats apply:

1. Results are **not a global snapshot**. Another client can update keys between commands, so score, rank, or follower counts might come from slightly different instants.
2. In Cluster, keys may reside on different shards. A Cluster-aware driver must route per node rather than sending everything over a standalone connection to an arbitrary node.

If business logic demands score and membership tier match one consistent version, design explicit consistency/versioning or co-located state instead of relying on pipelining alone.

## 11. Decision Scenario 3: Writing Multiple Hash Fields and Capping a List

### Updating Fields of One Hash

```bash
redis-cli HSET demo:choice:order:1001 status packed updatedBy worker-a retryCount 0
```

This is a single **multi-field command**, normally cleaner than pipelining three separate `HSET`s.

### Pushing an Event and Keeping Only the Last 100 Events

```text
MULTI
LPUSH demo:choice:recent:42 event-1001
LTRIM demo:choice:recent:42 0 99
EXEC
```

`LPUSH` and `LTRIM` are **two commands** needing an atomic boundary if readers must never observe a List longer than 100 items in between. Use a transaction (optionally pipelined) or a short script.

If you just need to append a batch of events to a List, `LPUSH`/`RPUSH` accept multiple values **in one command**, eliminating separate `LPUSH` calls.

### Do Not Confuse Element Cap with TTL

`LTRIM` caps element count in a List; `EXPIRE` removes **the entire key** on deadline. A pipeline of `LPUSH + EXPIRE` does not make both steps visible atomically. If both write and TTL must succeed together, use a transaction/script or a single command that natively supports expiry semantics.

## 12. Decision Scenario 4: Checking Preconditions Before Writing

Three examples requiring atomic logic:

1. Deduct stock only if sufficient.
2. Increment quota only if under limit.
3. Set status `paid` only while order is `pending`.

This is not merely a network problem. If two clients read stale values concurrently, firing faster with a pipeline **does not fix the race condition**.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: GET stock -> 1
    B->>R: GET stock -> 1
    A->>R: DECR stock -> 0
    B->>R: DECR stock -> -1
    Note over R: Pipelining does not check conditions
```

A check-before-write script like section 7 cleanly protects **a single key**. When multiple keys must change together, script/transaction design must respect slot constraints and validation.

**Important:** For "each order may deduct stock at most once", checking `stock >= qty` alone is still insufficient if the client retries after a timeout. Add an order ID/idempotency key or business guard in the target store.

## 13. Redis Cluster: Selecting Techniques by Hash Slot

In Redis Cluster, keys map into **16,384 hash slots**. That alters the choice among multi-key commands, pipelining, and scripts.

### 13.1. `MGET`/`MSET` and Multi-Key Commands

A multi-key Redis command like `MGET keyA keyB` normally requires **all keys in the same hash slot**. Otherwise, Redis Cluster returns `CROSSSLOT`.

```bash
# Run only against a lab Redis Cluster at illustrative port 7000.
redis-cli -c -p 7000 CLUSTER KEYSLOT 'demo:choice:{user42}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'demo:choice:{user42}:settings'
```

Both keys sharing `{user42}` map to the same slot. Never assume two keys sharing a prefix `demo:choice:` land in the same slot without a hash tag.

### 13.2. Pipelining Can Fan Out Across Multiple Connections/Nodes

A Cluster-aware Java client can distribute independent commands to the right shards and pipeline/async per node. Even so:

- Each node processes commands on its own node.
- There is no **global cross-node ordering** equivalent to a transaction.
- Topology errors, `MOVED`/`ASK`, reconnects, or failovers can impact in-flight requests.
- The driver may auto-retry certain commands; evaluate safety for commands with side effects.

Never reimplement slot routing by manually blasting all commands to one primary. Use a Cluster-aware client and measure actual behavior.

### 13.3. Multi-Key Scripts Need Declared KEYS in the Same Slot

```text
cart:{user42}:stock
cart:{user42}:reservations
cart:{user42}:dedup
```

A script touching these keys should receive them via `KEYS` and keep them in the same slot matching business scope.

Never lump every user under one `{global}` hash tag just to dodge `CROSSSLOT`, as that turns one slot into a RAM/CPU bottleneck.

### 13.4. Atomicity Does Not Span Shards

A multi-node pipeline does not create a distributed transaction. Nor does a script on one shard atomically mutate a key on another shard. If a workflow must update multiple shards or both Redis and an external database, build system-level consistency/idempotency rather than just cutting RTT.

## 14. Client-Side Caching: Related, Not a Replacement for Pipelining

**Client-side caching** keeps selected Redis values in application memory so a cache hit can **skip sending a command to Redis entirely**. That targets a **different** optimization goal from pipelining:

- **Pipeline:** send **multiple commands** more efficiently.
- **MGET:** send **fewer commands** for uniform operations.
- **Client-side caching:** on a cache hit, **do not send that read command at all**.
- **Script:** solves **data-dependent logic and atomicity**, not cache hits.

### 14.1. Cache Hits, Cache Misses, and Invalidation

```mermaid
flowchart TD
    Request["Java needs profile:user42"] --> Local{"Local cache has valid value?"}
    Local -->|"Yes"| Hit["Return from Java RAM"]
    Local -->|"No"| Redis["Redis GET / MGET"]
    Redis --> Populate["Store in local cache per policy"]
    Populate --> Answer["Return result"]
    Writer["Other client writes key"] --> Invalidate["Redis CLIENT TRACKING<br/>sends invalidation per config"]
    Invalidate --> Local
```

Redis provides **server-assisted client-side caching** via `CLIENT TRACKING` (Redis 6.0+). Redis can track keys a client read and send notifications when underlying data changes so the client evicts stale copies. How invalidations arrive, which connection receives them, and tracking scope depend on RESP2/RESP3, `REDIRECT`, `BCAST`, `NOLOOP`, and driver settings.

### 14.2. Conceptual Example with RESP3

On a RESP3 lab Redis connection:

```redis
CLIENT TRACKING ON
GET demo:choice:product:a
```

Another connection modifies the key:

```bash
redis-cli SET demo:choice:product:a updated
```

The tracked connection can receive an **invalidation push** for the read key. Yet display, queueing, and processing depend on the CLI/driver. Never treat those two commands as a full consistency test without checking the receiver/client cache.

**Never write a naive RESP parser assuming pipeline responses only hold `GET`/`SET` results**: RESP3 can emit asynchronous push/invalidation messages. Use a driver supporting RESP3/tracking with explicit ordering rules.

### 14.3. Local Caches Can Still Go Stale Despite Fast Pipelining

A fast `GET` pipeline does not stop a concurrent writer from mutating data **right after the read**. Client-side caching needs invalidation/TTL/versioning; never assume "read inside the same pipeline" yields a durable snapshot.

If using `NOLOOP` with tracking to suppress invalidations triggered by **this client itself**, the app must update or evict its local cache after its own writes. For non-idempotent writes or uncertain-outcome timeouts, reconcile state to avoid retaining stale data.

### 14.4. Batching Cache Misses

When multiple keys miss cache together, a service can:

1. Collect the exact list of IDs needing reload.
2. Use `MGET` for compatible same-slot keys, or pipeline independent `GET`s per node/batch.
3. Read replies in key order and handle nil/missing keys.
4. Populate the local cache with version/TTL while handling invalidations arriving mid-fetch.
5. Prevent a mass miss from causing a **cache stampede** via single-flight, TTL jitter, or concurrency caps.

This is a natural intersection of client-side caching and batching, yet **cache correctness** still needs dedicated design.

## 15. Java Lettuce: Bounded Pipeline Example

Lettuce exposes an async API and connection-level flush control. The example below illustrates **pipelining 5 independent increments** in one batch without Lua. Assumes Java 17, compatible `lettuce-core`, and standalone lab Redis at `127.0.0.1:6379`.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettucePipelineExample {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisAsyncCommands<String, String> redis = connection.async();
            String prefix = "demo:choice:java:counter:";
            List<RedisFuture<Long>> replies = new ArrayList<>();

            // Use a dedicated connection for this batch.
            connection.setAutoFlushCommands(false);
            try {
                for (int i = 1; i <= 5; i++) {
                    replies.add(redis.incr(prefix + i));
                }

                // Send buffered commands without awaiting each reply.
                connection.flushCommands();
            } finally {
                // Restore normal mode before any other operation.
                connection.setAutoFlushCommands(true);
            }

            // Results remain per-command; inspect each future.
            for (int i = 0; i < replies.size(); i++) {
                Long value = replies.get(i).get(3, TimeUnit.SECONDS);
                System.out.println("counter " + (i + 1) + " = " + value);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Key points:

- `setAutoFlushCommands(false)` buffers commands before dispatch; `flushCommands()` sends the batch onto the network.
- Each `redis.incr` remains **an individual `INCR` command**, not merged into one atomic operation across all five keys.
- `RedisFuture`s must be checked for errors/timeouts **individually**; never await one future and assume the rest succeeded.
- Never share a connection with auto-flush disabled across uncoordinated threads/requests; flush state belongs to the **connection**.
- This program demonstrates a small batch and has **no idempotency**: retrying when unsure which `INCR`s ran can double-increment counters.
- With large task counts, never keep unbounded Future lists or submit new batches when backlogs aren't draining.

### 15.1. Use Multi-Key/Multi-Field Commands Directly When Appropriate

For same-slot String keys, Java clients can call `mget` via sync/async APIs. For Hash fields:

```java
// Assumes an active RedisCommands<String, String> redisSync
// on a valid connection and fields within one Hash key.
String tier = redisSync.hget("demo:choice:user:42", "tier");

// When multiple fields are needed, use HMGET instead of separate HGETs.
// redisSync.hmget("demo:choice:user:42", "name", "tier", "points");
```

This is an API illustration snippet, **not a standalone Java class**, because `redisSync` is assumed. When benchmarking, use the exact API/codec and library version running in your project.

### 15.2. Invoking Scripts via Lettuce with the Right Output Type

Pattern:

```java
import io.lettuce.core.ScriptOutputType;

// Assumes an active RedisCommands<String, String> redisSync.
String stockKey = "demo:choice:stock:item42";

String lua = """
        local n = tonumber(ARGV[1])
        if not n or n < 1 or n ~= math.floor(n) then
            return redis.error_reply('INVALID_QUANTITY')
        end
        local raw = redis.call('GET', KEYS[1])
        if raw == false then return -1 end
        local current = tonumber(raw)
        if not current or current < 0 then
            return redis.error_reply('INVALID_STOCK')
        end
        if current < n then return 0 end
        redis.call('DECRBY', KEYS[1], n)
        return 1
        """;

Long result = redisSync.eval(
        lua, ScriptOutputType.INTEGER, new String[]{stockKey}, "1"
);
```

Choose `ScriptOutputType.INTEGER` because the script returns integer codes `-1`, `0`, `1`. Scripts returning Arrays/Maps/JSON Strings require different decoders and contracts. For multi-key scripts in Redis Cluster, verify same-slot placement and ensure the driver routes properly.

**Note:** the snippet does not store an `orderId`/idempotency marker, so **never blindly retry** after an uncertain timeout.

## 16. Batch Size Design and Backpressure

A common question is: **how many commands per pipeline?** No single number is optimal across every network, command, and payload.

### 16.1. Costs Grow When Batches Get Too Deep

Suppose each command returns ~10 KB. A 10,000-`GET` batch can produce **~100 MB of response payload**, excluding protocol framing, allocator overhead, Java objects, and other replies.

This is only an illustration using an assumed reply size. Likewise, a 10,000-key `MGET` can return massive data; this issue is not unique to pipelining.

Factors governing batch size:

- Real RTT between service and Redis.
- Mean and p99 command and response sizes.
- Command type: small `GET` differs from `HGETALL` on a large Hash.
- Concurrent client count and socket throughput.
- Redis CPU and headroom for other workloads.
- Output buffers, Java heap/GC, request timeouts.
- Redis Cluster layout and per-shard command distribution.

### 16.2. Empirical Approach

Step up gradually from small → medium → large batches, e.g., **16, 64, 256** commands (trial sizes only), while keeping concurrency bounded.

Measure after each step:

- Throughput (ops/s and API requests/s).
- Client p50/p95/p99 latency.
- Redis CPU, used memory, output buffers, and command execution time.
- Network traffic, Java heap/GC, incomplete Future count.
- Timeouts, reconnects, per-command errors.
- Impact on co-located workloads sharing the Redis instance.

If raising batch size from 64 to 256 gains only 3% throughput while doubling p99, it is likely a poor trade-off.

### 16.3. Backpressure Rules

A pipeline scheduler should bound:

```text
maxCommandsPerBatch
maxEstimatedBytesPerBatch
maxConcurrentBatches
maxOutstandingCommands
maxWaitForBatchReply
```

When limits are hit, **stop unbounded enqueuing**. Wait for a batch to complete, reject/offload work to a durable queue, or throttle producers per application policy.

Never close a connection over one slow command and retry an entire write batch without knowing execution state.

### 16.4. Avoid Mixing Heavy Commands Into Latency-Sensitive Batches

A batch with hundreds of small `GET`s plus one `SMEMBERS` on a million-member Set suffers from the heavy command. Even if the server could serve the `GET`s fast, the huge reply/processing cost delays batch completion.

Read large keys with appropriate paging/scan strategies and isolate them from latency-critical paths.

## 17. Errors, Timeouts, and Retries: Understand Scope of Success

### 17.1. A Pipeline Can Succeed Partially

Example:

```text
Command 1: SET key:a "1"           -> OK
Command 2: LPUSH key:a "item"       -> WRONGTYPE
Command 3: SET key:b "2"           -> OK
```

`LPUSH` fails because `key:a` is already a String, yet that **does not roll back** the two `SET`s. The client must inspect each command's outcome.

For multi-element commands, semantics belong to **one command**. For example, `MSET` is an atomic write across its keys on an appropriate node—unlike a pipeline of N `SET` commands.

### 17.2. Connection Lost While Batch Is In Flight

Scenario:

```text
Client enqueues 100 INCRs
flush
Redis already ran part or all of them
Network timeout; client misses full replies
```

You cannot assume none of the `INCR`s ran. Retrying can double-increment. For workflows with financial or order impact, enforce:

1. Unique business IDs.
2. Recording completion atomically within the same update unit where appropriate.
3. Post-timeout state reconciliation.
4. Bounded retry policies and metrics tracking blocked duplicates.
5. Durable backing stores when failover recovery requires them.

### 17.3. Idempotent vs. Non-Idempotent Commands

| Command / Behavior | Safe to Blindly Retry? | Notes |
| --- | --- | --- |
| `GET`, `MGET`, `HMGET` | Causes no duplicate write | Returned data may change over time |
| `SET key fixedValue` | Usually value-idempotent | TTL/side effects and versions can still differ |
| `HSET field fixedValue` | Usually field-value idempotent | Does not prevent overwriting newer updates |
| `INCR`/`INCRBY` | **No** | Can increment again |
| `LPUSH`/`RPUSH` | **No** by default | Can insert duplicate elements |
| `ZINCRBY` | **No** | Score can be added twice |
| `SADD` same member | Membership-idempotent | TTL, metadata, and return counts can differ |
| `DEL` already-deleted key | Idempotent for "absent" state | Cannot restore mistakenly deleted data |
| Script with check+write logic | Depends on design | Atomicity **differs from** idempotency |

"Idempotent in final state" does not satisfy every business rule. For example, retrying `SET` after another writer just updated the key can overwrite new data with stale data; use versions or conditional updates in such flows.

## 18. Benchmark Choices, Not Just Pipelining

### 18.1. Basic Redis Benchmark Tool

Run on an **isolated lab Redis**:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -P 1 -t get,set -q
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -P 16 -t get,set -q
```

- `-P 1` pipelines one request at a time; `-P 16` pipelines multiple requests per batch.
- `-c 50` simulates 50 concurrent connections per benchmark mode.
- `-n 100000` is the target request count, not a default measurement for real Java APIs.
- `-q` prints quiet summary lines; metrics/formats can vary by benchmark version.

**Never use these numbers to claim MGET beats Lua or vice versa.** Proper benchmarks model real payloads, schemas, cache hit ratios, topologies, consistency rules, and error paths.

### 18.2. Test Matrix

| Test Case | Workload | Keep Equivalent |
| --- | --- | --- |
| Sequential GET | 100 String keys per request | Same keys/values, concurrency, network |
| Batched MGET | 100 String keys in same slot/scope | Same total reply bytes, null handling |
| Pipelined GET | 100 independent GETs | Same data, batching, handle all replies |
| Lua 100 GET | Script wrapping 100 GETs | Also assess server stall and script response |
| Sequential HGET | 10 fields of one Hash | Same existing/missing fields |
| HMGET | 10 fields of one Hash | Same response schema |
| N independent increments | `INCR` in pipeline | Outcomes and retry semantics |
| Conditional stock | Lua/WATCH | Test concurrency and correctness before speed |
| Multi-shard GET | Cluster-aware async | Same slot distribution and per-shard load |

### 18.3. What to Measure?

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Also track on the application side:

- Request throughput and command throughput.
- End-to-end p50/p95/p99 latency.
- Total inbound/outbound bytes per request.
- Cache hit/miss rate and invalidation count.
- In-flight requests, Future queue depth, Java GC.
- Conflict retry rate if using `WATCH`.
- Script latency and error/timeout rates.
- Commands per request and batch counts.
- Cluster node skew/hot slots and replica lag.

`SLOWLOG` reflects server execution time for commands/scripts, **not full network RTT**. `INFO commandstats` does not measure Java endpoint SLAs. Combine Redis, client, and business telemetry.

## 19. Scenario Table: Which Tool to Choose?

| Requirement | Preferred Choice | Why |
| --- | --- | --- |
| Fetch 20 String keys in same slot | `MGET` | One command, ordered results |
| Fetch 5 fields in one Hash | `HMGET` | Avoids 5 separate `HGET`s |
| Write 10 fields in one Hash | Multi-pair `HSET` | Updates in one command |
| Add 50 members to a Set | Multi-member `SADD` | Fewer commands, atomic membership |
| Add 20 score/member pairs | Multi-pair `ZADD` | Writes in one command |
| Write multiple String keys in same slot | `MSET` | Command-level atomicity |
| Multiple independent GET/SCARD/TTL ops | Pipeline | No single native command covers all |
| 1,000 keys across slots in Cluster | Cluster-aware fan-out/pipeline | No single atomic cross-slot Redis `MGET` |
| Push to List and trim to N atomically | `MULTI/EXEC` or script | Prevents readers seeing intermediate state |
| Deduct stock only if enough | Lua/Function or WATCH | Needs conditional check-and-write |
| Increment a single counter | `INCR` | Single command is already atomic |
| Write String with TTL | `SET key value EX n` | One command sets both value and expiry |
| Client frequently reads slow-changing keys | Client-side caching with invalidation | Cache hits skip sending `GET` |
| 100-key cache miss | MGET/pipeline by batch and slot | Combines caching and network optimization |
| Running millions of background commands | **Bounded** pipeline batches | Avoids unbounded reply accumulation |
| Workflow across shards or external DB | System design with idempotency/outbox | Neither pipelining nor Lua gives distributed transactions |

## 20. Worked Practice Exercises

### Exercise 1 — Why Does MGET Differ from Pipelining Three GETs?

Given three String keys in the same slot, each with its own value.

**Question:** Choose `MGET` or pipeline three `GET`s? What if one key does not exist?

**Answer:** `MGET` is usually cleaner because one command expresses the job directly. It returns three slots in key order, with null at the missing position. Pipelining three `GET`s still runs three commands and produces three replies; it can fit when keys span slots and a Cluster client fans them out.

### Exercise 2 — Is Multi-Field HSET the Same as Multi-Key MSET?

**Answer:** No. `HSET key field value...` updates multiple **fields of one Hash key**; `MSET key value...` updates multiple **String keys**. They differ in schema, TTL behavior, and Cluster constraints.

### Exercise 3 — Does Pipelining Prevent Interleaving?

```text
LPUSH recent:42 event
LTRIM recent:42 0 99
```

**Answer:** No. Pipelining cuts round trips, yet another client can observe the List between the two commands. Use `MULTI/EXEC` or a script when both steps must run consecutively.

### Exercise 4 — Does a Script Roll Back When a Later Command Errors?

**Answer:** No. If a script runs `INCR` successfully and a later `LPUSH` hits `WRONGTYPE`, the counter remains incremented. Validate before side effects and design recovery/idempotency.

### Exercise 5 — Why Doesn't Pipelining GET Then DECRBY Protect Stock?

**Answer:** Because `DECRBY` is already sent before Java knows the `GET` result, and Redis does not check any condition automatically. Use a script/Function or `WATCH + MULTI/EXEC`.

### Exercise 6 — Redis Cluster with 8 Primaries: Will MGET on 100 Random Keys Always Work?

**Answer:** No. Native Redis `MGET` requires all keys in the same hash slot. Some clients fan out into multiple commands, yet the combined result is not an atomic cross-primary snapshot.

### Exercise 7 — Does a Larger Batch Size Always Reduce p99?

**Answer:** No. Overly large batches increase queueing, memory, output buffers, and reply processing time. Measure throughput alongside p95/p99, errors, and cross-workload impact before picking a limit.

### Exercise 8 — Pipeline of 100 INCRs Times Out: Is Retrying Everything Correct?

**Answer:** No. Redis may have run some or all of them. Retrying double-increments. Use idempotency keys and state reconciliation.

### Exercise 9 — Does CLIENT TRACKING ON Replace Pipelining with Cache Hits?

**Answer:** Client-side caching avoids sending `GET` when local cache entries remain valid; pipelining only reduces round-trip waits for commands that still must be sent. The two complement each other, though caching needs invalidation and stale-data handling.

### Exercise 10 — An API Needs 30 Fields from 30 Different Hash Keys. Is One HMGET Enough?

**Answer:** `HMGET` only reads multiple fields of **one Hash key**. Across 30 Hash keys, you need multiple `HMGET`/`HGET` commands, which can be pipelined/fanned out by slot, or revisit the data model if business needs justify it.

### Exercise 11 — When Use MSETNX Instead of a Script?

**Answer:** When the requirement is strictly "write all keys only if **none of the keys exist yet**" and all keys fit the valid command scope, `MSETNX` natively provides that atomic semantics. For complex checks on balances, versions, or schemas, use another approach.

### Exercise 12 — If the Goal Is Reducing Redis CPU, Is Pipelining Guaranteed Better Than a Multi-Element Command?

**Answer:** No. Pipelining still makes Redis parse and execute N commands. An appropriate multi-element command usually reduces command count, though it still processes data and builds responses; benchmark on your real workload.

## 21. Deployment Checklist

Before picking a batching strategy for a Java service:

1. **Semantics:** are these independent operations or a business rule needing conditions/atomicity?
2. **Native commands:** do `MGET`/`HMGET`/`HSET`/`SADD`/`ZADD`/`MSET` solve it directly?
3. **RTT:** does the network path have enough latency for pipelining to deliver meaningful gains?
4. **Payloads:** are request/reply bytes bounded? Do any commands read huge full keys?
5. **Concurrency:** could other clients observe intermediate state between commands?
6. **Cluster:** do keys in multi-key commands/scripts share a slot? Does the pipeline use a Cluster-aware client?
7. **Retries:** do commands have non-idempotent side effects? Is there post-timeout reconciliation?
8. **Batching:** are max commands, max bytes, and max outstanding futures bounded with backpressure?
9. **Transactions:** when non-interleaving is needed, are `MULTI/EXEC` or scripts used with runtime non-rollback understood?
10. **Scripts:** are inputs validated before writes, keys passed via `KEYS`, timeouts set, and versions/Functions managed?
11. **Client caching:** are tracking/invalidation or TTL/versioning configured, with clear hit/miss/stale rules?
12. **Java:** is every Future's result and error checked, and is connection auto-flush restored cleanly?
13. **Monitoring:** are p50/p95/p99, ops/s, Redis CPU, network, memory, output buffers, timeouts, and cache hit rates tracked?
14. **Benchmarking:** were alternatives compared on identical data, reply sizes, topology, and correctness?
15. **Recovery:** is there a plan for lost connections, primary failovers, or partially executed batches?

## 22. Key Takeaways

- **Multi-element commands** are usually the first choice when Redis already has a command expressing the exact job. They can cut both RTT and command count.
- **Pipelining** primarily reduces round trips and raises throughput; commands **remain independent**, can be interleaved by other clients, fail independently, and do not roll back automatically.
- **Lua/Redis Functions** fit when logic **must check a result before deciding a write** inside Redis, or needs a short server-side block atomic in execution schedule; they lack SQL-style runtime rollback.
- **MULTI/EXEC** provides an uninterrupted execution boundary across commands and can be combined with pipelining; **WATCH** supports optimistic concurrency.
- **Redis Cluster** forces attention to hash slots for multi-key commands and scripts; pipelines can fan out per node yet create no Cluster-wide transaction.
- **Client-side caching** avoids Redis reads on cache hits; pipelining sends commands that still hit Redis more efficiently. Invalidation, TTLs, and versioning address freshness.
- **Never blindly retry** pipelines, scripts, or transactions containing `INCR`/`LPUSH`/`DECRBY` after an uncertain timeout.
- **Bounded batches + backpressure + p95/p99 measurement** capture optimization gains without exhausting Redis or Java RAM.

The best technique is not the one with the "most advanced" name. Pick the **semantically right native command first**, use **pipelining for independent commands**, use **scripts or transactions when concurrency requires it**, and always verify **correctness, latency, and resource cost** on a production-like workload.

### References

- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Lua API](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)
- [Redis cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
