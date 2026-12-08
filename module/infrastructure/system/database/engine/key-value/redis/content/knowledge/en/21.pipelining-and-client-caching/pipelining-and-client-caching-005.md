# Pipelining with Transactions, Blocking Commands, and Cluster

## 1. The Problem: Cutting Round Trips While Preserving Redis Semantics

In a Java application using Redis as a cache, counter store, queue, and temporary state store, a single request sometimes has to send dozens or hundreds of commands. Calling each command and **waiting for its reply before sending the next** can make network latency (*round-trip time*, RTT) far larger than the time Redis takes to execute each command.

**Pipelining** allows a client to send a sequence of commands **without waiting for each command's reply before sending the next one**. Redis still executes commands according to protocol rules, while the client receives and matches the corresponding replies. It is an optimization for **network exchange and throughput**, not a new transaction mechanism.

For example, suppose an application needs to increment three counters:

~~~text
Without pipeline:
Client -- INCR A --> Redis -- reply --> Client
Client -- INCR B --> Redis -- reply --> Client
Client -- INCR C --> Redis -- reply --> Client

With pipeline:
Client -- INCR A, INCR B, INCR C --> Redis
Client <-- reply A, reply B, reply C -- Redis
~~~

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant R as Redis
    Note over C,R: Sequential sending, waiting for each reply
    C->>R: INCR A
    R-->>C: 1
    C->>R: INCR B
    R-->>C: 1
    C->>R: INCR C
    R-->>C: 1
    Note over C,R: Pipeline, multiple commands sent before reading all replies
    C->>R: INCR A
    C->>R: INCR B
    C->>R: INCR C
    R-->>C: 2
    R-->>C: 2
    R-->>C: 2
~~~

A common pitfall is thinking pipelining merges three commands into one: **pipelining does not make three commands an atomic operation**. On a Redis primary, commands from another client can still execute between commands sent by one client in a pipeline. If business invariants must hold across multiple commands, use **an appropriate atomic command, MULTI/EXEC, WATCH, or Lua/Redis Functions** within supported boundaries.

This lesson focuses on three interactions that determine correctness:

1. **Pipeline + transactions:** how to send MULTI, queued commands, and EXEC; why WATCH cannot be used as one predictable upfront command sequence.
2. **Pipeline + blocking commands:** why BLPOP, XREAD BLOCK, and XREADGROUP BLOCK should run on dedicated connections and never be mixed into ordinary batches.
3. **Pipeline + Redis Cluster:** how clients group by node/slot and handle MOVED/ASK, per-command errors, and partial results.

After this lesson, you will be able to design safe batches with Java Lettuce, verify errors/timeouts, and choose how to measure performance on real Redis.

## 2. How Does Pipelining Work at the Protocol Layer?

### 2.1. Client Sends First, Receives Replies Later

Redis uses the RESP request–response protocol. A command takes the form of an array of arguments, for example:

~~~text
*2\r\n
$4\r\n
INCR\r\n
$12\r\n
lab:pipe:ctr\r\n
~~~

The string above describes a RESP request with two arguments: **INCR** and key **lab:pipe:ctr**. The **\r\n** notation represents CRLF protocol bytes, not literal characters a user types between key parts.

A client can write consecutive encoded requests onto the same TCP socket. Redis emits the corresponding responses. For normal request–reply commands on **one connection**, the client must match replies to the commands sent in **order**; a response may be a valid result, null, or an **error reply**.

**Pipelining is not "sending one giant command"**. The server still receives multiple independent commands. There is no requirement that all commands in a batch succeed or fail together.

### 2.2. Timing Model

Suppose there are \(N\) small independent commands, network RTT is \(R\), and average server processing time per command is \(S\).

If the client waits for each reply, a simple estimate is:

\[
T_{\text{sequential}} \approx N(R+S)
\]

If all \(N\) commands are grouped into one sufficiently small pipeline batch, an ideal estimate is:

\[
T_{\text{pipeline}} \approx R+NS+T_{\text{encode/decode}}
\]

This **is not a latency guarantee formula**: TCP buffering, bandwidth, congestion, client processing, queues, the event loop, response payloads, and memory limits all play a role. Gains are substantial when **RTT dominates**; when Redis CPU is already saturated or commands are very heavy, pipelining does not raise the server's core processing capacity.

Illustrative example: 100 small commands over a ~2 ms RTT connection would wait ~100 network round trips sequentially, whereas a single pipeline batch can slash waiting time. Never use this example as a production throughput forecast without measuring.

### 2.3. Why Must Batch Size Be Bounded?

When a client sends commands faster than it reads results, replies can accumulate in the **Redis output buffer** or TCP/client buffers. An oversized batch can:

- Increase client memory by holding queued commands, futures, and pending results.
- Increase server memory pressure when the client cannot drain replies fast enough.
- Increase latency for other requests on the same node.
- Make it hard to tell which commands ran when an error occurs, especially if the client only surfaces a single generic exception.
- Retain more data in the application longer than necessary.

Split work into **bounded batches**, e.g., start testing at 50, 100, and 500 commands on a real workload rather than assuming 10,000 commands is always best. These are test milestones, **not rigid rules** for every system.

### 2.4. Reading Replies Is Mandatory

A pipeline must not be treated carelessly as "fire-and-forget" when the application needs outcomes. Redis can return:

~~~text
INCR counter:a       -> integer 1
SET key value        -> OK
HGET wrong-type-key  -> WRONGTYPE error
INCR counter:b       -> integer 8
~~~

An error on the third command **does not undo** the first, second, or fourth command. A client library typically exposes results via **Futures/Promises**, response lists, or per-command exceptions. Check **every reply** whenever business logic depends on the whole batch succeeding.

## 3. Pipeline, Batch, MULTI/EXEC, and Lua Are Four Different Concepts

| Mechanism | Goal | Atomicity | Can Branch on Previous Command's Result in the Same Round Trip? |
| --- | --- | --- | --- |
| Sequential calls | Simple, can use previous result to decide next command | Per command | **Yes**, but many round trips |
| **Pipeline** | Reduce network waiting time | **No** cross-command atomicity added | **No** before receiving replies |
| **MULTI/EXEC** | Execute queued commands consecutively on Redis | Redis transaction scope, **no general runtime rollback** | No: commands inside MULTI return QUEUED before EXEC |
| **WATCH + MULTI/EXEC** | Optimistic read–check–write when keys haven't changed | EXEC aborts if WATCH is invalidated | Branching logic stays on client, usually multiple round trips |
| **Lua/Redis Function** | Check conditions and mutate in one server-side trip | Script/function executes without interleaving; **no auto-rollback on runtime errors** | **Yes**, in logic inside Redis |

### 3.1. Pipelining Does NOT Lock Data

For example, two clients increment views using:

~~~text
Pipeline A: GET views; SET views 101
Pipeline B: GET views; SET views 101
~~~

If both read the old value `100`, there is still a risk of **lost update**. Furthermore, inside a plain pipeline, the client cannot know the returned `GET` value to compute the subsequent `SET` before replies arrive. Precomputing from a stale snapshot leaves the race condition intact.

For counters, use **INCR/INCRBY**. When multiple conditions must be checked, use WATCH/CAS or an appropriate script.

### 3.2. Pipelining Is Not Server-Side Parallel Execution

Redis generally serializes core data operations on the primary, even though I/O components, modules, or specific implementations may use multiple threads. Pipelining **overlaps network transmission with processing**, rather than spreading commands in a batch across different CPUs like a task pool.

To genuinely distribute load across multiple masters in Cluster, design keys to distribute across slots; enabling pipelining on one hot key will not spread it across shards.

### 3.3. There Is No "All-or-Nothing" in a Regular Pipeline

Suppose a batch contains three operations:

~~~text
SET order:901:status "paid"
INCR orders:paid
LPUSH order:901:events "payment-recorded"
~~~

If `LPUSH` fails with `WRONGTYPE`, the previous two commands may already have succeeded. If this is a business invariant, use an appropriate atomic boundary/check, or a state machine with repair. Never call a pipeline batch a **transaction** in business documentation merely because it traveled in one network burst.

## 4. Combining Pipelining with MULTI/EXEC

### 4.1. Sending a Transaction Without Waiting Between Commands

You can send the protocol sequence:

~~~text
MULTI
INCR lab:pipe:tx:counter
HSET lab:pipe:tx:record status accepted
EXEC
~~~

A client can pipeline **MULTI + commands + EXEC** on the **same connection** to eliminate round-trip waits. Redis still executes per its semantics:

1. `MULTI` returns **OK**.
2. Each inner command is queued and returns **QUEUED**.
3. `EXEC` runs the queued sequence and returns the actual result list or an abort status.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant R as Redis
    C->>R: MULTI
    C->>R: INCR counter
    C->>R: HSET record status accepted
    C->>R: EXEC
    R-->>C: OK
    R-->>C: QUEUED
    R-->>C: QUEUED
    R-->>C: [integer, integer]
~~~

**Atomicity** comes from **MULTI/EXEC**, **not from pipelining**. Pipelining here only optimizes how commands are sent.

### 4.2. Errors in MULTI Require Reading the EXEC Reply

Redis distinguishes:

- **Queue-time errors** (syntax/argument errors): `EXEC` can return **EXECABORT** and run none of the list.
- **Execution-time errors** (such as `WRONGTYPE`): one element in `EXEC`'s result array can be an error while the other commands still executed.
- **EXEC abort due to WATCH**: queued commands are not executed; reply is abort/null per library.
- **Timeout after sending EXEC**: the client does not know whether the transaction completed; never equate this with abort.

Example:

~~~text
MULTI
INCR lab:pipe:tx:a
LPUSH lab:pipe:tx:string-key x  # If key is a String, runtime error
INCR lab:pipe:tx:b
EXEC
~~~

Both `INCR`s **can still succeed** even though `LPUSH` hits `WRONGTYPE`. Pipelining does not change this rule and does not add rollback.

### 4.3. Do Not Mix Two Requests' Transactions on One Connection

`MULTI`/`WATCH` state is tied to a **Redis connection**, not a Java thread or HTTP request:

~~~text
Request A: MULTI
Request B: SET other-key 1
Request A: INCR counter
Request A: EXEC
~~~

If requests A and B share a connection currently inside `MULTI` without isolation, B's command gets queued into **A's transaction**. This is a severe bug even when each request uses its own Future.

**Rule:** use a dedicated connection or a client serialization/transaction API that guarantees strict per-transaction isolation. Never toggle connection-wide buffering across workers sharing a connection.

### 4.4. Pipelining Does Not Enable `if` Branching Inside MULTI

~~~text
MULTI
GET stock           -> QUEUED
IF stock > 0 ...    -> no GET result available here for Java to decide
DECR stock
EXEC
~~~

To "deduct stock only if enough remains", standard choices are:

- **WATCH + GET + client check + MULTI/EXEC**, with retry on conflict.
- **Lua/Function** checking and calling `DECRBY` in one operation.
- A conditional atomic Redis command, if built-in semantics match the business rule.

If you need `GET`'s result before deciding whether to send `DECR`, **waiting for the reply is necessary**; do not force the whole flow into an unbranched pipeline.

## 5. Pipeline and WATCH: Read–Check–Write Needs a Two-Phase Boundary

### 5.1. WATCH Monitors Keys Before EXEC

**WATCH** provides *optimistic concurrency control*. Redis watches one or more keys on **the client's connection**. If a watched key changes before `EXEC`, the transaction is **aborted**; the application re-reads state and retries when appropriate.

Example deducting inventory if `stock >= 1`:

~~~text
Read/decision phase:
    WATCH stock
    GET stock           -> must receive actual result
    if stock <= 0:
        UNWATCH
        return OUT_OF_STOCK

Conditional write phase:
    MULTI
    DECR stock
    EXEC                -> commits or aborts on conflict
~~~

These two phases **cannot be collapsed into one speculative batch while still checking in Java**, because `GET` must return before the app decides whether to send `DECR`.

### 5.2. Pipelining Can Be Used Within Each Phase

Suppose the app `WATCH`es two same-slot keys and reads three independent fields:

~~~text
WATCH account:{user42}:profile account:{user42}:limits
HMGET account:{user42}:profile status tier
GET account:{user42}:limits
~~~

The app can pipeline **independent reads** after `WATCH`, then **wait for all results** before deciding what mutations to queue in `MULTI`.

Once decided, **MULTI + update commands + EXEC** can validly be pipelined on the **same connection**. There is no "auto-pipeline" evaluating conditions between the two phases.

~~~mermaid
flowchart TD
    A["WATCH relevant keys"] --> B["Read state (reads may be pipelined)"]
    B --> C["Await replies, check invariants"]
    C --> D{"Allowed to write?"}
    D -- "No" --> E["UNWATCH, return rejection"]
    D -- "Yes" --> F["MULTI + writes + EXEC (may be pipelined)"]
    F --> G{"EXEC aborted?"}
    G -- "Yes" --> H["Bounded retry + backoff"]
    H --> A
    G -- "No" --> I["Inspect each command's reply"]
~~~

### 5.3. Design Mistakes Involving WATCH and Pipelining

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Pipeline WATCH, GET, DECR, EXEC without checking GET | Stock condition may fail; DECR still runs | Wait for GET data before deciding |
| WATCH on connection A, MULTI/EXEC on connection B | WATCH only applies to the connection that ran WATCH | Keep the same connection for the whole flow |
| Sharing a WATCH connection across HTTP requests | Requests' WATCH/MULTI states collide | Dedicated connection or client-guaranteed isolation |
| Infinite retries on EXEC abort | High contention causes starvation and load spikes | Bounded retries with jitter/backoff |
| Treating EXEC timeout as WATCH abort | EXEC may have committed with lost reply | Request ID/idempotency and reconciliation |
| Using WATCH to track a single Hash field | Redis WATCH tracks **keys**, not fields | Split state appropriately or use Lua CAS on field/revision |

**TTL note:** key expiration or eviction of a `WATCH`ed key can abort `EXEC`. Do not assume every abort comes from another client mutating data; after an abort, check fresh state and handle missing keys per policy.

### 5.4. When Lua Fits Better

If the rule is simply "read stock, compare with quantity, decrement if sufficient", a short Lua script/Function is usually cleaner than `WATCH` plus two round trips:

~~~lua
-- KEYS[1] = stock key; ARGV[1] = positive integer quantity
local amount = tonumber(ARGV[1])
local current = tonumber(redis.call('GET', KEYS[1]))
if not current or not amount or amount < 1
        or amount ~= math.floor(amount)
        or current < 0 or current ~= math.floor(current) then
    return redis.error_reply('ERR invalid stock/quantity')
end
if current < amount then
    return 0
end
redis.call('DECRBY', KEYS[1], amount)
return 1
~~~

Redis executes the script as a unit without other clients' commands interleaving. However, an overly long script blocks the server; runtime errors do not roll back writes performed before the error; and a successful `EVAL` with a **lost reply** still needs safe retry handling.

## 6. Pipelining and Blocking Commands: Avoid Self-Locking Your Connection

### 6.1. Blocking Commands Serve a Different Purpose from Pipelining

Commands that can **wait for new data** include:

| Command | Purpose | Blocking Condition |
| --- | --- | --- |
| **BLPOP / BRPOP** | Wait for and pop an element from a List | List has no matching element yet |
| **BZPOPMIN / BZPOPMAX** | Wait for a Sorted Set element | No matching member yet |
| **XREAD ... BLOCK** | Wait for Stream entries after an ID | No matching entries yet |
| **XREADGROUP ... BLOCK** | Wait for new entries in a consumer group | Group has no new entries for that request yet |

These commands help workers avoid polling Redis constantly. Their goal is to **park the request until data arrives or timeout expires**. Conversely, pipelining optimizes sending/receiving many ready-to-run commands.

### 6.2. Head-of-Line Blocking Hazard

Suppose a client sends these commands on the **same connection** without awaiting each response:

~~~text
BLPOP lab:pipe:queue 0
SET lab:pipe:flag ready
GET lab:pipe:flag
~~~

If the queue is empty, **BLPOP 0** waits indefinitely. Redis puts the client into a blocked state on the first command, so subsequent commands on **that same connection** cannot execute or return replies as a normal pipeline until the client is unblocked.

In particular, if the application expects an **`LPUSH` to the same queue** placed behind `BLPOP` on the **same connection** to wake up the earlier `BLPOP`, the design deadlocks: the trailing `LPUSH` cannot run while the connection is blocked. You need the **producer on an independent connection** or a different workflow model.

~~~mermaid
sequenceDiagram
    participant C as Connection A
    participant R as Redis
    participant P as Connection B (producer)
    C->>R: BLPOP queue 0
    Note over C,R: Connection A blocks when queue is empty
    C->>R: SET flag ready (sent next, no reply yet)
    C->>R: GET flag (sent next, no reply yet)
    P->>R: LPUSH queue item-1
    R-->>C: item-1 (BLPOP completes)
    R-->>C: OK (SET)
    R-->>C: ready (GET)
~~~

The diagram shows the logical order to illustrate the issue; client libraries may restrict what can be sent on a blocked connection or manage connection state in specific ways. **Never rely on the library to rescue a pipeline mixing blocking and non-blocking commands.**

### 6.3. Dedicated Connections for Blocking Commands

In Java, a clean layout is:

~~~text
Pool / connection A: normal commands, pipelined SET/GET/INCR
Connection B:       BLPOP or XREADGROUP BLOCK for worker-1
Connection C:       XREADGROUP BLOCK for worker-2
Producer:           XADD/LPUSH on an appropriate separate connection
~~~

Connections B and C act purely as consumers waiting for data. Once awakened, the worker processes the message and ACKs/writes results via a clearly designed API/connection; take care if any transaction or script relies on connection state.

**Not every worker literally needs its own raw socket in every library version**: some drivers handle multiplexing or dedicated connection management for blocking ops. Still, the invariant to maintain is **blocking commands must never stall unrelated commands**, and responses/timeouts/shutdowns must be safely managed.

### 6.4. BLOCK 0 Does Not Mean 0 Milliseconds

Among blocking Redis commands with timeout parameters:

- **BLPOP key 0**: waits indefinitely while empty.
- **XREAD BLOCK 0 ...**: waits indefinitely until an entry arrives.
- **XREADGROUP BLOCK 2000 ...**: waits up to ~2,000 ms for new entries.

Some commands take **seconds** (`BLPOP`) while Streams commands take **milliseconds** for `BLOCK`. Never assume `2` means two seconds across every command.

Align **client command timeouts** with blocking durations; e.g., a `BLOCK 5000` ms command with a 1000 ms client timeout causes repeated exceptions/reconnects even though Redis is healthy. For indefinite waits, implement **cancellation, shutdown, liveness checks**, or application-controlled timeouts.

### 6.5. Timed-Out Waits Differ from Network Errors

~~~text
BLPOP queue 1       -> nil when no item arrives in 1 second
XREAD BLOCK 1500 ... -> nil when no matching entry arrives
Connection timeout  -> uncertain whether request was processed
WRONGTYPE           -> key type/argument error, not "no data"
~~~

The application must distinguish **no data (normal idle)** from **driver/network timeouts** and **Redis error replies**. Collapsing all of them into an "empty queue" branch hides real operational failures.

### 6.6. Blocking Commands Inside MULTI/EXEC

**A blocking command executed inside a Redis transaction does not wait indefinitely like a standalone call.** For example:

~~~text
MULTI
BLPOP lab:pipe:queue 0
INCR lab:pipe:processed
EXEC
~~~

If the List is empty, `BLPOP` can return **nil immediately at `EXEC`** instead of blocking for a producer. The following `INCR` still runs, so this transaction **does not** guarantee "only increment processed when an element was actually popped".

Similarly, **`XREAD/XREADGROUP` with `BLOCK` inside `MULTI/EXEC`** is not how you build a consumer that waits for new data inside a blocking transaction. To atomically "pop if available and update stats", use Lua/Functions or an appropriate worker model; to wait for data, run the blocking read **outside** the transaction and handle processing with idempotency.

**Section conclusion:** blocking commands should be designed around **connection and worker lifecycles**, never stuffed into a large pipeline like a routine `GET`.

## 7. Streams and XREADGROUP: Pipelining, Pending Entries, and ACK Must Stay Separate

### 7.1. A Consumer Group Distributes Work, Not Completion

When Redis Streams use a consumer group, a worker typically:

1. Calls **XREADGROUP GROUP ... STREAMS key >** to read new entries.
2. Runs the Java handler / database write.
3. Calls **XACK** after the handler finishes successfully.

Using **BLOCK** on `XREADGROUP` lets workers wait for new entries without busy-polling. Received entries enter the group's **Pending Entries List (PEL)** until ACKed. **Pipelining does not change the PEL and does not automatically provide exactly-once processing.**

~~~text
Producer (connection P):
  XADD lab:pipe:events * taskId T1 type indexing
  XADD lab:pipe:events * taskId T2 type indexing

Consumer (connection C, may block):
  XREADGROUP GROUP workers consumer-a COUNT 10 BLOCK 2000
      STREAMS lab:pipe:events >
  -> receives entry ID, payload; new entries become pending

Handler:
  processes one entry successfully
  XACK lab:pipe:events workers <entry-id>
~~~

**Never ACK the entire batch immediately when XREADGROUP returns.** If the worker crashes before running the handler, ACKed entries are gone from pending and won't be recovered via group mechanics.

### 7.2. Can XACK Be Pipelined?

Yes, once the application has **verified individually that each entry completed processing**. For instance, if the handler committed three independent entries:

~~~text
XACK stream group ID-1
XACK stream group ID-2
XACK stream group ID-3
~~~

The client can pipeline these `XACK` commands to cut RTT. However, if `ID-2` hasn't finished processing, never pipeline an ACK for it merely because the others succeeded.

For the same stream and group, **XACK key group ID-1 ID-2 ID-3** is already a single multi-ID command; in many cases it is simpler than pipelining three separate commands. When checking the ACK count reply, remember it returns **the number of IDs actually removed from the PEL**, not the number of business tasks succeeded in the database.

### 7.3. Pipelining Processing Does Not Create Business Completion Order

If workers A and B receive different entries, task T2 can finish before T1 even if T1 has a smaller ID. If Java pipelines multiple state-update commands derived from entries, **send order** on one connection does not impose commit order across all external systems outside Redis.

For workflows requiring **sequential processing per account/order ID**, consider partitioning by business key or version checks in the database, rather than relying only on Stream entry ID order or future completion order.

### 7.4. Reading Pending Differs from Reading New Entries

~~~text
XREADGROUP ... STREAMS stream >
    -> reads new entries not yet delivered in the group.

XREADGROUP ... STREAMS stream 0
    -> re-reads this consumer's own pending history.
~~~

Reading pending entries with ID `0` does not share the same `BLOCK` behavior as reading new entries with **>**. To rescue another consumer's pending entries, use **XCLAIM/XAUTOCLAIM** with an idle-time policy; Redis won't reassign them just because a new consumer pipelines `XREADGROUP`.

### 7.5. Retrying XADD and Auto-Generated IDs

When a producer sends **XADD key * ...**, Redis can create the entry and then the response gets lost. If the producer retries **XADD with `*`**, Redis can create a **new entry with a new ID**: pipelining or not, it does not deduplicate automatically. You need a **business event ID**, an idempotent/inbox consumer, or an outbox pattern.

Never assume Redis Streams and consumer groups guarantee "every request sent once, every handler executed once" across all failures.

### 7.6. Separate Connections by Role

~~~mermaid
flowchart LR
    P["Producer: short XADD pipeline"] --> S["Redis Stream"]
    S --> C["Consumer: XREADGROUP BLOCK dedicated connection"]
    C --> H["Idempotent handler"]
    H --> A["XACK after commit"]
    A --> S
~~~

When using **pipelined XADD** for high ingest throughput, keep **XREADGROUP BLOCK** connections isolated. If producer and consumer share a blocked connection, `XADD` commands queued behind `BLPOP`/`XREADGROUP` can stall as shown in section 6.

## 8. Pipelining in Redis Cluster: Group by Node, Still Respect Hash Slots

### 8.1. Every Key Has a Slot Owner

Redis Cluster partitions keys across **16,384 hash slots**. One master owns each slot at any given moment, and topology can shift due to resharding or failover. For single-key commands, a Cluster-aware client routes requests to the right node.

Example:

~~~text
cache:user:1     -> slot s1 -> master A
cache:user:2     -> slot s2 -> master B
cache:user:3     -> slot s3 -> master A or C
~~~

In a multi-key pipeline, **no single socket to one node** can substitute for proper routing across all slots. A Cluster-aware Redis client can typically:

1. Determine the key/slot for each command.
2. Select the connection to the corresponding master.
3. Pipeline commands targeting **the same node** over that node's connection.
4. Collect replies from multiple nodes and correlate them back to each request/future.
5. Handle slot redirects or node errors per client capabilities/policy.

~~~mermaid
flowchart TD
    C["Java RedisClusterClient"] --> R["Route by key/slot"]
    R --> A["Pipeline node A: GET k1, SET k3"]
    R --> B["Pipeline node B: GET k2, INCR k4"]
    R --> D["Pipeline node C: GET k5"]
    A --> F["Map responses back to right futures"]
    B --> F
    D --> F
~~~

**Commands in one pipeline hitting different nodes can finish at different times.** There is no guarantee that the entire batch commits in one atomic cluster-wide order.

### 8.2. Pipelining Single-Key Commands Differs from Multi-Key Commands

Distinguish two cases:

~~~text
Pipeline of:
  GET keyA
  GET keyB
  SET keyC value
~~~

Each command above touches **one key**. A Cluster-aware client can route each command individually to different nodes, even if the three keys live in different slots.

Conversely:

~~~text
MGET keyA keyB
MULTI; DECR keyA; INCR keyB; EXEC
EVAL script 2 keyA keyB
~~~

These **multi-key atomic** operations must satisfy the **same hash slot** constraint in Redis Cluster. Pipelining **does not bypass CROSSSLOT**, does not create distributed transactions across multiple masters, and does not merge two independent `MGET`s into one consistent snapshot.

Some clients provide high-level APIs that auto-split or aggregate certain multi-key commands, so verify **the exact library semantics and limits**. Never mistake client fan-out for server support of cross-slot transactions.

### 8.3. Hash Tags for Multi-Key Transactions

Key names:

~~~text
stock:{shop42}:sku7
reservation:{shop42}:req901
~~~

Both keys share `{shop42}`, landing in the same slot. This helps when a Lua script or transaction must update both stock and reservation for the same shop.

However:

~~~text
stock:{shop42}:sku7
stock:{shop43}:sku9
~~~

may map to two different slots. You cannot bundle both into one atomic multi-key transaction simply by pipelining **MULTI/EXEC**.

**Trade-off:** all keys with the same hash tag concentrate in one slot on one master. Tagging the entire system with `{all}` can turn one master into a hot shard and negate most Cluster scaling benefits.

### 8.4. MOVED, ASK, and Topology Changes Mid-Pipeline

During resharding/failover:

- **MOVED**: node indicates the slot moved permanently to another node; client must update/refresh topology.
- **ASK**: temporary redirect during migration, generally requiring **ASKING** before the command on the target node per protocol.
- **TRYAGAIN/CLUSTERDOWN** or network errors: may require waiting or checking Cluster health.

In a pipeline sent across nodes, some commands can succeed, some get `MOVED`/`ASK`, and some time out. **Unconditionally retrying the entire batch is dangerous**, especially with `INCR`, `LPUSH`, or `XADD` generating auto IDs.

A Cluster-aware client may auto-handle certain redirects/retries. Still, verify max retry counts, redirect behavior inside pipelines, and how futures report errors in your exact client version. Never assume writes already processed on an old node roll back automatically on failover.

### 8.5. Use RedisClusterClient Instead of Standalone RedisClient

In Lettuce, **RedisClient** generally connects to a single Redis instance/endpoint, while **RedisClusterClient** supports Redis Cluster topology and routing. A pipeline producer spanning multiple slots needs a client with **Cluster-aware routing**:

~~~text
RedisClient               -> Redis instance / standalone
RedisClusterClient        -> Redis Cluster, slot-based routing
~~~

When reading replicas (if supported by client/config), remember replicas can **lag behind the primary**. Pipelining multiple `GET`s across different replicas does not create a globally consistent read snapshot and does not guarantee read-your-writes after a recent primary write.

### 8.6. Cluster Pipelines Must Also Measure Key Distribution

A 100-command batch hitting one master behaves differently in latency from a 100-command batch spread across 8 masters:

- Different numbers of sockets to send/receive on.
- Per-node batch size may be too small or too big.
- Throughput is capped by the hottest node.
- Results assemble only when slower nodes finish.
- One node failure may impact only part of the batch.

Therefore measure **per-node pipeline size**, percentage of commands hitting hot slots, and `MOVED`/`ASK` rates—not just total commands/sec sent by Java.

## 9. Partial Results, Timeouts, and Idempotency in Pipelines

### 9.1. Three Distinct States of a Write Command

| Observed State | Meaning | Safe to Retry Immediately? |
| --- | --- | --- |
| **Success reply received** | Server processed command per its semantics | No retry needed, though consider durability/failover |
| **Redis error reply received** | Server returned explicit error: syntax, WRONGTYPE, OOM, etc. | Must classify; retry only if justified |
| **Timeout, disconnect, no reply** | Client is unsure whether command executed | **Do not blindly retry non-idempotent writes** |

In a 10-command pipeline, the first 6 may succeed, 1 may error, and the connection may drop before the rest arrive. You cannot conclude "none of the batch ran" or "all 10 definitely ran".

### 9.2. Some Commands Retry More Safely Than Others

| Operation | If Resent After Timeout | Design Direction |
| --- | --- | --- |
| **GET key** | Re-reads; value may have changed | Generally retryable within latency budget |
| **SET key fixed-value** | Rewrites same value; usually key-idempotent | Consider TTL, version, and related side effects |
| **SADD set member** | Does not duplicate member | Usually retry-friendly if key/TTL/semantics are stable |
| **INCR counter** | Increments **again** | Request ID + transaction/script, or reconciliation |
| **LPUSH list item** | Can add duplicate element | Deduplication or event ID |
| **XADD stream * ...** | Can create new ID and duplicate entry | Outbox/inbox/idempotent consumer |
| **DECR stock** | Can decrement stock again | Lua checking request ID and invariants |
| **XACK group id** | Usually returns 0 if already ACKed | Check PEL state and handler outcome; never ACK before processing |

**Idempotent** here means **repeating the same operation causes no unintended side effects within the defined scope**. For instance, `SET` with a value can still reset TTL/notifications or overwrite a newer update from another worker, so do not blindly call it safe in every CAS scenario.

### 9.3. Assign a Request ID Before Sending a Batch

For critical business operations, assign a stable ID. When resending after a timeout, the application can:

1. Look up the **result/marker for the request ID** at an authoritative store.
2. If already completed, return the prior result without repeating side effects.
3. If incomplete or uncertain, continue or reconcile per contract.

If the marker and Redis mutation must be atomic, put both in the **same Lua script or same-slot transaction**, while still accounting for runtime errors, persistence, and failover. If side effects hit external databases/HTTP services, implement idempotency there or use outbox/inbox patterns.

### 9.4. A Batch Cannot Be Treated as a Single Business Decision

Consider a three-step order pipeline:

~~~text
DECR stock
SET reservation confirmed
XADD order-events * type confirmed
~~~

If the third command fails or times out, concluding "order succeeded" from the first two replies is wrong. Conversely, if `XADD` ran but its reply was lost, retrying `XADD *` can emit duplicate events.

A better design **keeps invariants and result markers in an atomic unit where appropriate**, then publishes events via an outbox/deduplicating consumer. Use pipelining primarily to optimize steps that are **already independent or designed for individual error handling**.

## 10. Java Lettuce: Pipelining and Awaiting Every Future

### 10.1. Preparing a Client in Standalone Mode

Examples use **Lettuce** against standalone Redis at **127.0.0.1:6379**, without TLS/password, for lab purposes. Production apps must configure connections, auth, timeouts, retries, and appropriate library versions. A Redis connection here is used exclusively by the batch below, never shared with other workers.

With Lettuce, **async** calls return a **RedisFuture** without waiting immediately. Clients can issue consecutive commands; depending on flush/batching settings, they form a pipeline on the connection. To demonstrate a **batch deliberately flushed once**, we temporarily disable connection auto-flush for the batch scope.

### 10.2. Full Example: 20 INCRs in One Pipeline

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettucePipelineExample {
    private static final String KEY = "lab:pipe:java:counter";

    private LettucePipelineExample() {}

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                // Initialize lab key synchronously BEFORE disabling auto-flush.
                connection.sync().set(KEY, "0");
                RedisAsyncCommands<String, String> async = connection.async();
                List<RedisFuture<Long>> results = new ArrayList<>();

                connection.setAutoFlushCommands(false);
                try {
                    for (int i = 0; i < 20; i++) {
                        // Only buffers commands on the connection.
                        results.add(async.incr(KEY));
                    }
                } finally {
                    // Crucial: flush before waiting on any future.
                    connection.flushCommands();
                    connection.setAutoFlushCommands(true);
                }

                int ok = 0;
                for (int i = 0; i < results.size(); i++) {
                    // Errors/timeouts can occur on EACH future.
                    Long value = results.get(i).get(5, TimeUnit.SECONDS);
                    System.out.printf("INCR #%d -> %d%n", i + 1, value);
                    ok++;
                }
                System.out.println("Completed replies: " + ok);
                System.out.println("Final value: " + connection.sync().get(KEY));
                connection.sync().del(KEY); // Delete only the lab key.
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

In an isolated lab, with no other writers and no errors, replies run from **1 to 20**, and the final `GET` returns **20**.

**Caution:** this demo **deliberately uses `INCR` so ordering is easy to see**. If the connection drops after flushing and before all replies arrive, **never blindly rerun all 20 `INCR`s** in real business logic; some or all may already have incremented.

### 10.3. Why Must Disabling Auto-Flush Use a Dedicated Connection?

**setAutoFlushCommands(false)** alters flushing at the **connection level**, not just inside one Java method. If the same connection is shared across requests, another request may:

- Have its commands swept into someone else's batch.
- Wait on a future that is never flushed.
- Experience unexpected latency spikes because a long operation holds the connection.
- Leak into another request's `MULTI`/`WATCH` if transaction state exists.

Therefore, only use this pattern when you hold **exclusive control over the connection for the entire batch**. For normal traffic, use library-managed batch/pipeline APIs or async commands auto-flushed by the client if throughput meets requirements; you do not always need to disable auto-flush.

### 10.4. Never Await a Future Before Flushing

Broken code:

~~~java
connection.setAutoFlushCommands(false);
RedisFuture<String> value = connection.async().get("lab:pipe:key");
String result = value.get(); // Can hang forever because the command wasn't flushed.
connection.flushCommands();
~~~

Fix by following **queue commands → flush → await responses**. In production, always enforce timeouts/cancellation so requests don't hang forever when Redis is unresponsive.

### 10.5. Correlating Outcomes and Errors

In the 20-command batch above:

- Each future maps to **one command**.
- One future failing does not mean all other futures failed.
- One future timing out does not prove whether a command ran or not.
- Never inspect only the last future and assume the whole batch succeeded, especially when commands are conditional or return distinct statuses.

In real apps, instead of a bare list of futures without context, track:

~~~text
operationId, key, commandType, RedisFuture, businessRequestId
~~~

After flushing, inspect each result individually and feed errors into telemetry/state tracking for safe retry decisions. Never log sensitive raw payloads.

### 10.6. Batch Size and Backpressure in Java

For a stream of millions of events, never accumulate one million `RedisFuture`s in RAM and flush once. Use a bounded batch loop:

~~~text
for each chunk of 200 events:
    acquire dedicated/pipeline connection
    submit commands for that chunk
    flush
    await/observe each result with timeout
    record failures and resolve uncertain outcomes
    release buffer/connection
~~~

**200** is only a starting point for benchmarking. Bound concurrency by **in-flight futures, RAM, output buffers, payload sizes, network, and p99 latency**. Batch event count should match reply volume; 200 `GET`s returning large JSON carry a very different cost from 200 `INCR`s returning integers.

## 11. Java Connection Design for Transactions, Blocking Reads, and Cluster

### 11.1. One Connection Should Not Hold WATCH While Serving General Pipelines

Example connection topology:

~~~text
HTTP read service:
    connection/pool A -> pipelined GET, MGET within permitted scope

Business transaction:
    connection B -> WATCH -> GET -> MULTI -> writes -> EXEC
                    held exclusively until completion

Queue consumer:
    connection C -> XREADGROUP BLOCK 2000 ... >
                    with dedicated shutdown/reconnect handling

Cluster:
    RedisClusterClient -> routes commands by slot / node connection
~~~

If an HTTP request uses connection B while a transaction is open, it can corrupt `WATCH`/`MULTI` state; if it uses blocked connection C, it stalls. Separating by role makes latencies and errors far easier to observe.

### 11.2. WATCH Pseudocode in Java

~~~text
for attempts in 1..MAX_ATTEMPTS:
    borrow dedicated connection
    WATCH inventoryKey
    stock = GET inventoryKey
    if stock < requestedQty:
        UNWATCH
        return OUT_OF_STOCK

    MULTI
    DECRBY inventoryKey requestedQty
    result = EXEC
    if result is WATCH_ABORT:
        release connection
        backoff with jitter
        continue
    if result has error:
        return ERROR_OR_RECONCILE
    return RESERVED
return BUSY
~~~

This pattern **does not prevent duplicate execution** if the client loses the response after `EXEC`. For a safe reservation API, record a request ID and outcome atomically alongside the inventory mutation or in an authoritative transactional store.

### 11.3. Blocking Reads in Java Should Have an Independent Lifecycle

Consumer pseudocode:

~~~text
while serviceRunning:
    messages = XREADGROUP GROUP workers consumer-a
                   COUNT 10 BLOCK 2000 STREAMS stream >
    if no messages:
        continue  # Normal idle timeout.
    for message in messages:
        if processIdempotently(message):
            XACK stream workers message.id
        else:
            recordFailureAndLeavePending(message.id)
~~~

A new or restarted consumer also needs a path to **re-read its own PEL** and **claim** overly idle entries. A loop reading **>** never automatically picks up old pending entries.

Dedicate appropriate connections/concurrency for blocking reads, align client timeout with `BLOCK`, and never "optimize" by putting `XREADGROUP BLOCK` at the front of a pipeline full of unrelated writes.

### 11.4. Cluster-Aware Client and In-Flight Commands

Lettuce provides **RedisClusterClient** for Redis Cluster. Conceptual setup:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public final class ClusterConnectionExample {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                RedisURI.create("redis://127.0.0.1:7000"));
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            // Demo: async send multiple single-key commands; client routes by slot.
            var async = connection.async();
            var f1 = async.get("lab:pipe:cluster:one");
            var f2 = async.get("lab:pipe:cluster:two");
            // Must await/handle BOTH futures and errors/redirects per policy.
            System.out.println(f1.toCompletableFuture().join());
            System.out.println(f2.toCompletableFuture().join());
        } finally {
            client.shutdown();
        }
    }
}
~~~

This Java example requires a **real Redis Cluster lab** with a seed at port 7000; if you only have standalone on 6379, do not run the Cluster snippet expecting success. Routing, topology refresh, `MOVED`/`ASK` retries, and batching vary across Lettuce versions/configs; never assume **`setAutoFlushCommands(false)`** on a cluster connection has identical physical-connection behavior to standalone.

### 11.5. Library Exceptions Are Not All One Type

A Java Redis client can throw:

- **RedisCommandExecutionException** for returned Redis command errors.
- **RedisCommandTimeoutException** for timed-out commands.
- Connection/IO errors for closed sockets, Redis failovers, or routing issues.
- Validation/serialization errors before commands are even sent.

Never write **`catch (Exception) { retryWholePipeline(); }`**. Classify **pre-send errors**, **confirmed error replies**, and **uncertain outcomes**, and combine that with each command's idempotency semantics.

## 12. redis-cli Practice: Comparing Sequential, Pipelined, Transactional, and Blocking Flows

**Environment:** standalone Redis at `127.0.0.1:6379`, Redis CLI, and a terminal supporting POSIX shell syntax for the **`printf`** examples. On Windows PowerShell, the `printf`/escape syntax below does **not** apply verbatim; use WSL/Git Bash or the Java Lettuce code in section 10. Operate only on keys prefixed with **`lab:pipe:`** in your lab environment.

### Step 1 — Create the Initial Counter

~~~bash
redis-cli -p 6379 SET lab:pipe:ctr 0
redis-cli -p 6379 GET lab:pipe:ctr
~~~

Initial `GET` returns **0**. Never use a production key for benchmarking or testing commands with side effects.

### Step 2 — Send Three Sequential INCRs

~~~bash
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 GET lab:pipe:ctr
~~~

With no other writers, the final value is **3**. Each `redis-cli` invocation here runs a regular single command, not a pipeline. CLI process startup time also affects timings, so never use the combined duration of four processes as a fair benchmark against long-lived Java connections.

### Step 3 — Use redis-cli --pipe with RESP

~~~bash
# Example for Bash/Zsh/WSL: printf produces RESP bytes (real CRLF).
# Three INCR commands are sent through one input stream.
printf '*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n' | redis-cli -p 6379 --pipe
redis-cli -p 6379 GET lab:pipe:ctr
~~~

The key **`lab:pipe:ctr`** is 12 bytes long, so RESP declares **`$12`**. If all three commands are delivered, the final value is **6**. **`--pipe`** mode is meant for bulk command/protocol streaming; its output primarily reports transfer/error counts and is not an API for fetching individual `INCR` values for business logic.

Deliberately declare the wrong byte count in **an isolated test environment** to see the framing error: RESP measures **byte length**, not Unicode character count; therefore in normal client code, prefer a library that encodes commands properly rather than hand-crafting RESP.

### Step 4 — Pipeline MULTI + Commands + EXEC

Reset the counter and send a transaction using the same RESP mechanism:

~~~bash
redis-cli -p 6379 SET lab:pipe:ctr 0
printf '*1\r\n$5\r\nMULTI\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*1\r\n$4\r\nEXEC\r\n' | redis-cli -p 6379 --pipe
redis-cli -p 6379 GET lab:pipe:ctr
~~~

With valid lab data, the final counter is **2**. Here, the two `INCR`s are grouped inside **MULTI/EXEC**. Pipelining delivers the command sequence without waiting between steps; the transaction provides the consecutive execution boundary on the Redis primary.

To see the step-by-step **OK / QUEUED / EXEC** replies, open an **interactive `redis-cli`** session and enter sequentially:

~~~text
MULTI
INCR lab:pipe:ctr
INCR lab:pipe:ctr
EXEC
~~~

This interactive example does not prove pipelining; it demonstrates transaction semantics. Use one continuous connection—never run `MULTI` and `EXEC` in separate `redis-cli` invocations.

### Step 5 — WATCH Must Read Results Before Deciding

In terminal A, using an interactive `redis-cli` session:

~~~text
WATCH lab:pipe:ctr
GET lab:pipe:ctr
~~~

In terminal B:

~~~bash
redis-cli -p 6379 INCR lab:pipe:ctr
~~~

Back in terminal A:

~~~text
MULTI
INCR lab:pipe:ctr
EXEC
~~~

Because the key changed after `WATCH`, A's `EXEC` **aborts**. This does not test whether `INCR` can execute halfway; it proves `WATCH` detects modifications occurring between the read and write phases. For business logic, A must **re-read** and re-check conditions when retrying.

### Step 6 — Blocking Commands Need a Producer on Another Connection

Terminal A:

~~~bash
# Wait up to 2 seconds; 2 in BLPOP is in seconds.
redis-cli -p 6379 BLPOP lab:pipe:queue 2
~~~

If there is no producer, after ~2 seconds the result is nil. To observe success, run `BLPOP` again and while it waits, have terminal B run:

~~~bash
redis-cli -p 6379 LPUSH lab:pipe:queue task-1
~~~

A now receives **the key name and item `task-1`**, then unblocks. Terminal B uses a separate connection, so `LPUSH` can execute even while A is waiting.

If you run:

~~~text
MULTI
BLPOP lab:pipe:queue 0
INCR lab:pipe:processed
EXEC
~~~

in an interactive session on an empty queue, `BLPOP` inside a transaction **does not wait indefinitely**; `BLPOP` returns nil and `INCR` still executes. Therefore never use this pattern claiming "only increment processed after receiving a task".

### Step 7 — A Simple Streams Consumer Group

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:pipe:stream demo 0 MKSTREAM
redis-cli -p 6379 XADD lab:pipe:stream "*" taskId T1 type indexing
redis-cli -p 6379 XREADGROUP GROUP demo worker-a COUNT 1 STREAMS lab:pipe:stream ">"
redis-cli -p 6379 XPENDING lab:pipe:stream demo
~~~

After reading, the entry is **pending** in group `demo`. Use the **actual ID** from `XADD`/`XREADGROUP` output to ACK:

~~~text
XACK lab:pipe:stream demo <actual-entry-id>
~~~

Using **`XREADGROUP ... BLOCK 2000 STREAMS lab:pipe:stream >`** with no new entries waits up to about two seconds. Avoid `BLOCK 0` in the CLI without a clean exit/control plan.

### Step 8 — Redis Cluster Cannot Be Simulated by One Standalone Redis

In a properly deployed test Redis Cluster, you can test:

~~~text
Key A: lab:pipe:{team1}:a
Key B: lab:pipe:{team1}:b    -> same hash slot as A
Key C: lab:pipe:{team2}:a    -> may belong to a different slot
~~~

Try a multi-key transaction or Lua script with A and B vs. A and C; the cross-slot case fails with **CROSSSLOT**. A pipeline batch of **single-key GETs** to A and C can route across nodes if the client is Cluster-aware. Never point **`redis-cli --pipe`** at one seed node and expect full `RedisClusterClient`-style fan-out/redirect handling.

### Step 9 — Clean Up Only Lab Data

~~~bash
redis-cli -p 6379 DEL lab:pipe:ctr lab:pipe:queue lab:pipe:processed
redis-cli -p 6379 DEL lab:pipe:stream lab:pipe:tx:counter lab:pipe:tx:record
redis-cli -p 6379 DEL lab:pipe:tx:a lab:pipe:tx:b lab:pipe:tx:string-key
redis-cli -p 6379 DEL lab:pipe:java:counter
~~~

Clean up only lab keys and only after no workers remain active. Never end a lab with `FLUSHDB`/`FLUSHALL`.

## 13. Pipelining and Client-Side Caching: Understanding Invalidation's Role

### 13.1. Two Different Optimization Layers

**Pipelining** cuts round trips when the application **still sends commands to Redis**. **Client-side caching** keeps certain values in Java application memory so a cache hit **avoids calling Redis altogether**.

| Aspect | Pipeline | Client-Side Caching |
| --- | --- | --- |
| Goal | Cut network wait trips across many commands | Cut network requests on cache-hit reads |
| Where is the data? | Still in Redis; results returned to client | Copies in client memory |
| Need to manage freshness? | Calls still see data as of Redis execution time | **Yes**, must manage TTL/invalidation/stale state |
| Adds multi-command atomicity? | No | No |
| Eliminates failover issues? | No | No, adds stale-cache hazards |

### 13.2. CLIENT TRACKING and Invalidation Messages

When Redis and the client support **client-side caching/tracking**, Redis can track read keys and emit **invalidation** messages when corresponding data changes. With RESP3, these can be **push messages**; with RESP2, redirect/dedicated notification connections may be required depending on client and version.

If an application both pipelines multiple `GET`s and uses tracking:

- Never build a custom parser assuming every incoming socket byte is the reply to the next `GET`.
- Use a client/driver that understands invalidation messages and evicts the right cache keys.
- Manage cache invalidation across reconnects/topology changes and miss/stale windows.
- Never treat pipelined `GET`s as a **consistent snapshot** while data changes concurrently.

Conceptual flow:

~~~text
Java request 1:
    GET product:42 (cache miss) -> Redis -> store result in local cache

Java request 2:
    local cache hit -> skips Redis

Writer:
    HSET product:42 price 199

Redis tracking:
    emits appropriate invalidation -> Java must evict/update cache
~~~

This is a conceptual flow, not a guarantee that invalidation always arrives before the next Java request runs. Continuous updates, connection loss, or races between `GET` replies and invalidations must be handled by the caching library per protocol.

### 13.3. Client Caching Does Not Replace WATCH or Transactions

Never write:

~~~text
stock = localCache.get(stockKey)
if stock > 0:
    redis.DECREMENT(stockKey)
~~~

assuming the local cache invalidates fast enough to keep stock non-negative. For **business invariants**, check and mutate at the source with an appropriate atomic boundary (conditional commands, WATCH/CAS, Lua, transactional DB)—never base critical decisions on a potentially stale local copy.

### 13.4. Weighing Cache Hit Ratio and Pipelining Together

If 90% of `GET`s are local cache hits, the remaining pipelined `GET` batches shrink dramatically. Conversely, high mutation rates cause constant invalidations and cache churn, eroding caching gains.

Measure separately:

- **Local cache hit ratio** and requests actually reaching Redis.
- Latency of remaining commands after excluding cache hits.
- Invalidation traffic cost, apply delay, and reconnect overhead.
- Connections allocated to tracking, blocking workers, pipelines, and transactions.

Do not tune pipeline batch size against total HTTP requests when only a small fraction of requests hit Redis.

## 14. Performance and Operations: Measure Properly, Avoid Oversized Pipelines

### 14.1. A Benchmark Requires a Fair Baseline

To verify whether pipelining helps your system:

1. Run the **same command set**, same payloads, and same read/write mix in both sequential and pipelined modes.
2. Use **long-lived connections** in both modes to avoid process/socket startup skew.
3. Measure **network RTT**, throughput (ops/s), per-batch duration, and p50/p95/p99 latency.
4. Test bounded **batch sizes**: 1, 20, 50, 100, 500 are exploratory starting points, not universal defaults.
5. Track client/server memory, output buffers, Redis node CPU, and in-flight command counts.
6. In Cluster, measure **per node** and by slot/hot key, not just aggregate commands from the app.
7. Test both with idle Redis and under production-like background load.

If most latency sits in Java handlers, external databases, repeated TLS handshakes, or saturated Redis CPU, pipelining may not improve end-to-end latency proportionally to RTT savings.

### 14.2. High Throughput Does Not Always Mean Good Latency

A worker accumulating 10,000 `GET`s into one batch may achieve more commands/second while forcing the first request to **wait for the batch to fill**, raising memory, and delaying the final response. For low-p99 interactive APIs, smaller batches flushing by **command count or max age** usually balance better.

Illustrative policy example:

~~~text
flush when 100 commands reached
or flush after max 3 ms from batch start
or flush before a request hits its deadline
~~~

Thresholds like 100 and 3 ms must be validated empirically. **Never let a request wait to fill a batch longer than its own deadline.**

### 14.3. Monitoring Output Buffers and Connections

Common Redis inspection commands:

~~~bash
redis-cli -p 6379 INFO clients
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO stats
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 CLIENT LIST
~~~

In **`CLIENT LIST`** and `INFO clients`, exact fields/metric names can vary by Redis version. Watch for signals of:

- **Active connections**, blocked connections, and idle connections.
- Growing client **output buffers**; the client may not be draining replies fast enough.
- Growing **input buffers** or queues when clients send very rapidly.
- **Rejected connections**, timeout errors, and dropped connections.
- Specific slow commands in **SLOWLOG**, alongside Redis CPU and memory.

**SLOWLOG** measures server-side command execution time above a threshold, excluding full network wait and client-side queueing. Combine **Lettuce future/flush telemetry, network RTT, pool waits**, and Redis server metrics.

### 14.4. Separate Metrics by Workload Type

| Workload Type | What to Observe |
| --- | --- |
| Small pipelined GET/SET | Batch size, RTT, bytes/result, p99 |
| Pipelined INCR/XADD | Request ID count, duplicate count, unknown outcomes |
| MULTI/EXEC | EXEC aborts, runtime errors, transaction latency |
| WATCH/CAS | Conflict rate, retry count, elapsed time between WATCH and EXEC |
| Lua/Function | Script runtime, blocked server time, error outcomes |
| BLPOP/XREAD BLOCK | Blocking duration, normal timeouts, blocked connection count |
| XREADGROUP + XACK | Pending count, consumer lag, oldest pending age, duplicate handling |
| Redis Cluster | MOVED/ASK rate, involved node count, hot slots, partial failures |
| Client-side cache | Cache hit ratio, invalidation count, reconnect/stale observations |

A pipeline with low transport errors yet a **high command error rate** (WRONGTYPE, OOM, READONLY) is still unhealthy. Conversely, an `XREADGROUP BLOCK` worker frequently returning nil because no events arrived is **not necessarily** an operational error.

### 14.5. Failures and Appropriate Responses

| Symptom | Possible Cause | Response |
| --- | --- | --- |
| Pipeline slower than sequential calls | Batch too small, huge payloads, saturated CPU, bad client buffering | Profile and inspect RTT/throughput |
| Future never completes | Forgot flush, blocked connection, socket failure | Check auto-flush, blocking commands, and timeouts |
| Stuck behind BLPOP 0 | Blocking command holds connection, producer queued behind it on same socket | Use dedicated producer connection, bound BLOCK |
| XREADGROUP BLOCK returns nil | Timeout expired with no new entries | Handle idle branch, do not alert as Redis error |
| MULTI/EXEC has one command error | WRONGTYPE or runtime error | Inspect individual EXEC results; do not assume rollback |
| EXEC returns abort | WATCHed key mutated | Re-read, bounded retry |
| Redis returns CROSSSLOT | Transaction/script/multi-key spans slots | Fix key/hash-tag design or architecture |
| MOVED/ASK in batch | Slot moved or stale topology | Cluster-aware retry per command and policy |
| Timeout during writes | Unclear whether commands ran | Idempotency/reconciliation, no blind retries |
| XADD creates duplicate events | Retried `XADD *` after lost reply | Event ID and idempotent consumer |
| Output buffer surges | Client sends fast without reading results | Shrink batch/in-flight limits, drain responses steadily |
| Local cache stale | Tracking misses invalidations or connection dropped | Invalidate/rebuild cache, verify client support |
| Latency high on only one node | Hot slot/key or overloaded node | Inspect key distribution and topology |
| READONLY error | Client sent writes to a replica | Target primary properly and track failovers |

### 14.6. Recovery Plan When Connection Drops Mid-Pipeline

Suppose a client sent 500 commands and did not receive all replies:

~~~text
sent:       500
acknowledged-success: 320
acknowledged-error:     3
unknown-outcome:       177
~~~

These numbers are **an example of application tracking state**, not a built-in Redis classification. The client must mark each operation's status, record the 320 confirmed successes, classify the 3 clear errors, and handle the **177 unknown-outcome commands** via idempotency or reconciliation. Never treat those 177 commands as guaranteed not to have executed simply because replies didn't arrive.

If a system cannot accurately reconcile critical writes, redesign the write path from the start: batch commands with request IDs and markers, a transactional outbox, or an alternative store supporting idempotent commits.

## 15. Decision Checklist and Self-Check Questions

### 15.1. Selection Matrix

| Problem | Usually Suitable Approach | Avoid |
| --- | --- | --- |
| 200 independent GETs on standalone Redis | **Pipeline/async batch** with bounded size | Waiting 200 RTTs unnecessarily |
| 200 INCRs independent of other business state | **Pipelined INCR** if retry semantics are acceptable | Retrying whole non-idempotent batch after timeout |
| Updating two related fields that must run together | **Multi-field HSET** or suitable MULTI/EXEC | Issuing two SETs and treating pipeline as a transaction |
| Deducting stock only if sufficient | **Lua/Function** or WATCH/CAS | GET then DECR in a pipeline |
| Sending transaction commands with lower RTT | **Pipelined MULTI + commands + EXEC** | Thinking pipelining provides atomicity |
| Reading to let Java decide writes | **WATCH → read → decide → MULTI/EXEC** | Branching without awaiting GET |
| Worker waiting on List/Stream | **BLPOP/XREAD BLOCK** on dedicated connection | Mixing into regular GET/SET pipelines |
| ACKing multiple committed entries | **Multi-ID XACK** or controlled ACK pipeline | ACKing before processing |
| Batching across keys in Redis Cluster | **Cluster-aware client** routing each command | Sending all keys to one seed node |
| Multi-key atomic transaction in Cluster | **Same hash slot** | Expecting pipelining to transact across slots |
| Tracked local cache | **Client supporting protocol-compliant invalidation** | Using stale cache for stock/permission checks |

### 15.2. Dangerous Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Pipelining means all commands run in parallel inside Redis." | Pipelining cuts waits between requests; the server still executes commands per its semantics. |
| "Same pipeline means atomic." | Pipelining does not guarantee multi-command atomicity. |
| "Pipeline + MULTI means every error rolls back." | MULTI/EXEC does not provide general runtime-error rollback. |
| "You can WATCH, GET, compute, EXEC in one blind batch." | You must receive GET data to decide; WATCH also requires the same connection. |
| "BLPOP 0 means don't wait." | Timeout 0 in BLPOP means wait indefinitely. |
| "BLPOP inside MULTI waits for data then commits." | Inside transactions, blocking commands do not behave like normal waiting consumers. |
| "XREADGROUP returning an entry means work is done." | Entries remain pending until ACKed, and handlers need idempotency. |
| "Pipelining makes XACK safe even if the handler fails." | Premature XACK destroys recovery capability. |
| "Every command in a Cluster pipeline must share one slot." | Independent **single-key** commands can route across slots; **transactions/multi-key** have stricter rules. |
| "Standalone RedisClient automatically routes Cluster pipelines." | Requires a Cluster-aware client and topology configuration. |
| "MOVED/ASK means no commands in the batch ran." | Partial success and per-command retries can occur. |
| "Timeout = Redis didn't write." | Commands may have committed while responses were lost. |
| "Checking the last future proves the whole pipeline succeeded." | Every future/command must be checked. |
| "Disabling auto-flush only affects the current thread." | Flush state can apply to **the whole connection**. |
| "Client-side caching automatically provides transactional consistency." | Local caches can go stale; invariants must be checked at an authoritative source. |

### 15.3. Self-Check Questions

1. How does pipelining reduce RTT, and does it make three `SET` commands atomic?
2. When is a single **`INCRBY`** command better than GET → compute in Java → SET?
3. If the third command in a five-command pipeline returns `WRONGTYPE`, are the other four automatically cancelled?
4. Why can you pipeline `MULTI + INCR + HSET + EXEC` yet still need to inspect `EXEC`'s per-command results?
5. Why must `WATCH` and `GET` be separated from the `MULTI/EXEC` phase when Java decides based on the `GET` value?
6. Does `WATCH` monitor a single Hash field or the whole key?
7. Why does pipelining `BLPOP queue 0` followed by `LPUSH queue item` on the same connection risk deadlock?
8. What is the timeout unit difference between `BLPOP` and `XREAD BLOCK`?
9. Does `BLPOP` with timeout 0 inside `MULTI` wait indefinitely for an element?
10. After `XREADGROUP`, if the Java handler errors, should you pipeline `XACK` for that entry to save RTT?
11. Why are ACKing an entry and `XTRIM`ming a stream two separate concerns?
12. Does Redis Cluster allow pipelining separate single-key `GET`s across multiple slots? How does that differ from `MGET` or a two-key Lua script?
13. What do hash tags do, and why shouldn't you use one tag for the entire system?
14. Does `MOVED`/`ASK` in a pipeline prove every command failed?
15. Why is retrying an entire `INCR` pipeline after a network timeout dangerous?
16. In Lettuce, why must you flush before awaiting `RedisFuture`s when auto-flush is disabled?
17. Why shouldn't a connection holding `WATCH`/`MULTI` or blocking reads be shared arbitrarily across HTTP requests?
18. How does client-side caching differ from pipelining? Why doesn't invalidation replace CAS when deducting stock?
19. When comparing benchmarks, why must you keep payloads identical, use long-lived connections, and measure p95/p99?
20. What metadata would you store to recover 100 unknown-outcome commands after a connection drop?

### 15.4. Suggested Answers

1. The client sends multiple commands before awaiting replies; it creates no atomicity across commands.
2. When incrementing a counter with no extra conditions; `INCRBY` is atomic.
3. No, pipelining does not roll back other commands.
4. `QUEUED` is not the business outcome; `EXEC` can abort or contain per-command runtime errors.
5. Java cannot decide without receiving `GET`; both `WATCH` and `EXEC` must run on the right connection.
6. `WATCH` monitors keys.
7. The leading blocking command holds the connection, preventing the trailing command from running to unblock it.
8. `BLPOP` uses seconds; Streams `BLOCK` uses milliseconds.
9. No; blocking operations inside `MULTI/EXEC` do not wait as they do standalone.
10. No; ACK only after the handler completes per contract.
11. `XACK` clears consumer-group pending state; `XTRIM` trims underlying stream data.
12. Yes if a Cluster-aware client routes individually; multi-key atomics require the same slot.
13. Places keys in the same slot for valid transactions/scripts, at the cost of concentrating load on one slot.
14. No; some commands may have executed or succeeded.
15. `INCR` can increment again; requires request IDs and reconciliation.
16. The future can wait forever if the command was never flushed from the buffer.
17. Transaction and blocking states belong to the connection, inviting command mixing and stalls.
18. Caching keeps local copies while pipelining still sends commands to Redis; critical decisions need atomic source-of-truth checks.
19. Differing data/process setups skew throughput and latency conclusions.
20. Operation ID, command, key, payload fingerprint, business request ID, response state, and reconciliation data.

### 15.5. Design Exercise

Design a Java service receiving a batch of 500 product update events, where:

- Some events only **SET** a deterministic cache key.
- Some events must **INCR** a counter without double-incrementing on retry.
- One consumer reads a Stream via **XREADGROUP BLOCK 2000**.
- One workflow must deduct stock only if sufficient.
- Keys are spread across multiple Redis Cluster masters.
- The application uses a local cache with invalidations.

Present the **connection architecture**, classify which commands are pipelined vs. placed in Lua/transactions, explain `XACK` management, and define the retry policy when 30 futures fail to receive replies. Specify latency, command error, pending, cache hit ratio, and `MOVED`/`ASK` metrics to confirm healthy behavior under rising load.

**Conclusion:** **Pipelining is a tool for cutting round trips—not a transaction, lock, or deduplication mechanism.** Paired with **MULTI/EXEC**, pipelining only optimizes transmission; with **WATCH**, you need a read phase before deciding; with **BLPOP/XREAD/XREADGROUP BLOCK**, isolate connections to avoid stalls; with **Redis Cluster**, clients must route by slot/node and handle per-command errors. In Java applications, pipelining gains only hold value alongside preserved atomicity boundaries, idempotency, backpressure, proper reply handling, and unknown-outcome recovery policies.
