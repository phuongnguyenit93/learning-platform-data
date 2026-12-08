# WAITAOF: Prerequisites and Scope of Confirmation

## 1. The Problem: When Redis Returns OK, How Durable Is the Data?

In a Java system using Redis as a cache, counter, session store, Redis Streams broker, or key-value store, operations like **SET**, **HSET**, **INCR**, and **XADD** usually finish very fast. A write command returning success from the Redis primary only confirms that the operation was processed according to command semantics. **It does not by default confirm that the data has been fsynced to the AOF of the primary or replicas.**

For example, the application sends:

~~~text
Java Client                  Redis primary                 Redis replica
    |                           |                               |
    |----- SET order:42 paid -->|                               |
    |<---------- OK ------------|                               |
    |                           |-------- replicate ----------->|
    |                           |--- append/fsync AOF ...        |--- fsync ...
~~~

If the primary loses power right after returning OK, the data may not have reached a replica yet or may not have been synced to storage. Likewise, a replica receiving the command has not necessarily **fsynced** that command to its own AOF.

**WAITAOF** is a Redis command allowing an application to request **waiting for AOF fsync confirmation** for prior write commands on **the same connection**, from the current Redis primary and/or a specified number of replicas. It increases practical data safety yet **is not a consensus protocol**, does not turn Redis into a strongly consistent system, and does not create durable cross-system transactions with SQL or payment services.

~~~mermaid
sequenceDiagram
    participant J as Java connection A
    participant P as Redis primary (AOF)
    participant R as Redis replica (AOF)
    J->>P: SET order:42 paid
    P-->>J: OK
    P->>R: Replicate write
    J->>P: WAITAOF 1 1 2000
    Note over P: Wait for local fsync to reach required offset
    Note over R: Wait for replica to fsync required offset
    R-->>P: Report fsynced AOF offset
    P-->>J: [1,1] if both meet target
~~~

In this lesson, **menuLevel1: Replication** places `WAITAOF` in context with **replication**, **AOF persistence**, **failover**, and Java application correctness.

### Learning Objectives

After studying this lesson, you will be able to:

1. State the **Redis version, AOF configuration, command permissions, and node role** required to use `WAITAOF`.
2. Read the exact syntax **WAITAOF numlocal numreplicas timeout** and its **two-integer** reply.
3. Explain why **SET and WAITAOF must share the exact same Redis connection**.
4. Distinguish **WAIT confirming replication** from **WAITAOF confirming AOF fsync**.
5. Evaluate **timeouts, missing replicas, MULTI/EXEC, Lua, Cluster, and failover** without overpromising.
6. Implement examples with **redis-cli** and **Java Jedis**, checking replies against required thresholds.
7. Design telemetry, retry/idempotency, and recovery plans aligned with RPO/RTO.

## 2. Prerequisites and Availability

### 2.1. Redis Must Support the WAITAOF Command

**WAITAOF was introduced in Redis Open Source 7.2.0.** An older Redis server will return an unknown command error. A newer `redis-cli` client does not make an older server support the command.

Verify on the exact endpoint your application uses:

~~~bash
redis-cli -p 6379 INFO server
redis-cli -p 6379 COMMAND INFO WAITAOF
~~~

`COMMAND INFO` verifies whether the server knows the command, yet does not prove AOF is enabled on primary/replicas or that the topology has enough replicas. Managed/proxy environments may apply different permissions, routing, and command support; check your actual deployed service/version directly.

### 2.2. WAITAOF Must Be Called on the Primary

Per Redis semantics, **WAITAOF cannot be used on a replica instance**. Replicas are responsible for receiving and confirming AOF fsyncs to the primary; applications wait through the primary for the corresponding write stream.

~~~bash
redis-cli -p 6379 INFO replication
~~~

In the output, check for **role:master** (i.e., primary in modern terminology) and associated replica info. If a client connects only to a read-only replica, never try calling `WAITAOF` on the replica expecting confirmation for a write executed on another primary.

In Redis Cluster, connect/route to the **primary owning the hash slot of the written key**. Connections via proxies or service endpoints must preserve the **same connection and write-command context** required by `WAITAOF`.

### 2.3. Local Acknowledgement Requires Local AOF Enabled

Illustrative configuration:

~~~conf
appendonly yes
appendfsync everysec
~~~

If you want to request **numlocal=1**, the Redis primary must have **AOF** enabled. If local AOF is disabled, **WAITAOF 1 ...** is invalid and may return an error. Enabling RDB snapshots (**save**) does not substitute for AOF when confirming local fsync via `WAITAOF`.

Valid confirmation target combinations:

| Target | Illustrative Arguments | Prerequisite |
| --- | --- | --- |
| Wait only for local AOF | **WAITAOF 1 0 2000** | Primary has AOF enabled |
| Wait only for one replica's AOF | **WAITAOF 0 1 2000** | A replica receives writes and fsyncs AOF |
| Wait for local and one replica | **WAITAOF 1 1 2000** | Primary and at least one replica have active AOF |
| Wait for local and two replicas | **WAITAOF 1 2 3000** | Primary and at least two replicas can confirm |

Specifying **numlocal=0** merely **omits the mandatory local fsync condition**; it does not make Redis prevent local fsync or force the local return count to 0. If local AOF has fsynced, the returned result may still report the local confirmation count.

### 2.4. Replicas Must Have AOF to Provide Fsync Acknowledgements

A replica can receive and apply the replication stream in RAM **without `appendonly` enabled**. In that case, the replica cannot count as having **fsynced AOF** toward `WAITAOF`'s target.

Verify on **every node expected to contribute confirmations**:

~~~bash
# On primary:
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO persistence

# On replica (exact replica endpoint, if authorized):
redis-cli -p 6380 CONFIG GET appendonly
redis-cli -p 6380 INFO replication
redis-cli -p 6380 INFO persistence
~~~

Port **6380** is only a lab replica example. Never infer that a replica has AOF enabled merely because the primary does; each node's configuration and I/O state can differ.

### 2.5. ACLs and Deployment Environments

Per Redis documentation, `WAITAOF` belongs to ACL categories including **@slow, @blocking, @connection**. Systems enforcing least privilege may need to explicitly permit **+waitaof** under ACL rules rather than granting full administrative rights.

Check:

- Server genuinely supports Redis **7.2+** or compatible service.
- Connection has permissions for required **SET/HSET/XADD** and **WAITAOF**.
- AOF on required nodes is active with no write/fsync errors.
- Topology has enough replicas **online and caught up with the write stream**.
- **Client-side timeout** is longer than the blocking command's expected timeout.

If any prerequisite is missing, **never treat a below-target `WAITAOF` reply as proof that the write never occurred**.

## 3. WAITAOF Syntax and Reading the Result

### 3.1. Official Syntax

~~~text
WAITAOF numlocal numreplicas timeout
~~~

| Argument | Value | Meaning |
| --- | --- | --- |
| **numlocal** | **0 or 1** | Whether local primary must fsync AOF |
| **numreplicas** | Non-negative integer | Minimum replicas required to confirm AOF fsync |
| **timeout** | Non-negative integer, **milliseconds** | Maximum wait time; **0 means wait indefinitely** |

Example:

~~~text
WAITAOF 1 1 2000
~~~

Meaning: wait for **local primary** and **at least one replica** to fsync all preceding write commands on the **current connection**, or reply after **2,000 ms**.

Do not mistake timeout **2000** for 2,000 seconds or 2 minutes. In other Redis commands like **BLPOP**, timeouts may be in seconds; **WAITAOF uses milliseconds**.

### 3.2. Reply Always Contains Two Integers

`WAITAOF` returns a **two-integer array** (in RESP2 and RESP3):

~~~text
1) (integer) <localCount>
2) (integer) <replicaCount>
~~~

Where:

- **localCount**: 0 or 1, indicating whether the local primary has fsynced the connection-scoped writes to AOF.
- **replicaCount**: number of replicas that confirmed AOF fsync up to the matching offset.

Condition under which the app may declare "requested confirmation level achieved":

\[
\text{localCount} \geq \text{numlocal}
\quad \land \quad
\text{replicaCount} \geq \text{numreplicas}
\]

Example requesting **WAITAOF 1 2 1500**:

| Reply | Target Met? | Interpretation |
| --- | --- | --- |
| **[1,2]** | **Yes** | Local and at least two replicas reported fsync |
| **[1,3]** | **Yes** | More replicas confirmed than requested |
| **[1,1]** | **No** | Local achieved, only one replica confirmed |
| **[0,2]** | **No** | Two replicas achieved, local not yet achieved |
| **[0,0]** | **No** | Neither required confirmation achieved at reply time |

**`WAITAOF` does not return a `SUCCESS`/`FAILED` boolean to evaluate thresholds for the application.** Even on timeout, it returns whatever confirmation counts exist at that moment; timeout never rolls back written data.

### 3.3. Quick Trial Cases

~~~text
SET lab:wa:example "v1"
WAITAOF 1 0 2000
=> usually [1,0] if local AOF works properly

WAITAOF 1 1 2000
=> [1,1] if a replica confirms AOF in time
=> [1,0] can also occur when no eligible replica confirms
~~~

**Both `SET` and `WAITAOF` must run on the exact same connection.** These lines illustrate a **single interactive `redis-cli` session**, not two independent `redis-cli` shell invocations executed sequentially.

### 3.4. Timeout Does Not Mean the Write Operation Failed

~~~text
T0: SET lab:wa:order:42 paid -> OK
T1: WAITAOF 1 1 500
T2: primary fsynced but replica hasn't yet
T3: 500 ms expires -> [1,0]
T4: replica may fsync afterward
~~~

At T3, the application knows only that the **local + 1 replica target was not confirmed within the wait window**. It does not know that `SET` was undone (Redis does not roll back `SET` like that), nor can it conclude the replica will **never** receive the data.

API design should include a dedicated state such as **ACK_LEVEL_NOT_MET** or **UNCERTAIN_DURABILITY**, then verify/reconcile appropriately instead of repeating non-idempotent writes.

### 3.5. Timeout 0 Means Wait Indefinitely

~~~text
WAITAOF 1 1 0
~~~

If required replicas cannot supply AOF fsync, the request can **wait indefinitely** per Redis semantics unless the client disconnects or another condition terminates it. In production Java/HTTP APIs, always use a **finite timeout** and clear cancellation policy.

In particular, setting Redis timeout to 2 seconds while client command timeout is only 500 ms causes the **client to time out before Redis replies**, increasing ambiguous outcomes.

## 4. Per-Connection Confirmation Scope and Replication Offset

### 4.1. Why Must You Use the Same Connection?

Redis remembers a **replication offset associated with the latest writes performed by each client connection**. When `WAITAOF` is invoked, Redis uses that marker to check whether local storage and which replicas have fsynced an offset greater than or equal to the required position.

~~~mermaid
flowchart LR
    C["Connection A"] --> W["SET key=v1"]
    W --> O["Redis records write offset for A"]
    O --> B["WAITAOF on A"]
    B --> P["Check local fsynced offset"]
    B --> R["Check replica fsynced offsets"]
    P --> D["[localCount, replicaCount]"]
    R --> D
~~~

Crucially, **`WAITAOF` does not inspect any key by name, re-read key values, or wait on writes from all other clients in the system**. It confirms writes **belonging to the calling connection's context**, up to the offset Redis tracked for it.

### 4.2. Right vs. Wrong Patterns

**Right** pattern on a single connection:

~~~text
Connection A:
    SET lab:wa:order:42 paid
    WAITAOF 1 1 2000
    -> check [local, replicas]
~~~

**Wrong** pattern:

~~~text
Connection A:
    SET lab:wa:order:42 paid

Connection B:
    WAITAOF 1 1 2000
~~~

Connection B does not carry A's write marker. Even if B returns non-zero counts, the result **is not designed to confirm the `SET` issued on A**.

Similarly, two separate shell runs **do not share the same connection**:

~~~bash
# INTENTIONALLY SHOWING WRONG WAY: two different redis-cli processes.
redis-cli -p 6379 SET lab:wa:order:42 paid
redis-cli -p 6379 WAITAOF 1 1 2000
~~~

Use an **interactive `redis-cli` session** or a **Java client pinning a dedicated connection** for both the write and `WAITAOF`.

### 4.3. Multiple Consecutive Writes on the Same Connection

~~~text
Connection A:
    HSET lab:wa:order:42 status paid
    INCR lab:wa:metrics:paid
    XADD lab:wa:events * orderId 42 event paid
    WAITAOF 1 1 2500
~~~

If those valid writes executed on the same primary, `WAITAOF` waits for AOF fsync confirmations up to the offset covering **all preceding writes on connection A**, without needing to call `WAITAOF` after each command.

However, **those three commands do not become an atomic transaction** merely by preceding one `WAITAOF`. Updates from other clients can interleave between them, and if one command fails at runtime, the others may still succeed.

When three steps must preserve a business invariant together, consider an **atomic command, `MULTI`/`EXEC`, or Lua/Function** first, then call `WAITAOF` after the valid operation completes.

### 4.4. Splitting Connections in Java Breaks the Confirmation Boundary

Some Java clients/pools can assign different connections across two API calls. Example:

~~~text
repository.saveOrder()  -> borrow connection #12 -> HSET -> release
durability.waitForAof() -> borrow connection #03 -> WAITAOF
~~~

Even if both operations hit the same Redis hostname, they **do not** share the same connection. Never design a `WAITAOF` helper without connection context assuming it confirms writes made elsewhere by other services.

Instead, structure it as:

~~~text
borrow dedicated connection
    write(command)
    waitAOF(requiredLocal, requiredReplicas, timeout)
    check reply counts
release connection
~~~

When using transactions, hold the connection exclusively from **`MULTI` through `EXEC` and `WAITAOF`**. With Redis Cluster, also use the exact connection/router for **that slot's primary**.

### 4.5. WAITAOF Does Not Confirm the Write Operation Actually Succeeded

If a client sends a **mismatched-type `HSET`** and Redis returns `WRONGTYPE`, and then calls `WAITAOF`, the fsync reply does not turn the failed command into a valid change. The application must verify:

1. Did the **write command** return a valid reply meeting business rules?
2. Did **`WAITAOF`** meet the requested local/replica counts?
3. Do **external data/commits outside Redis** also need checking?

All three checks must align with the business contract. A `WAITAOF` `[1,1]` reply cannot substitute for validating the write itself.

## 5. How Do WAIT and WAITAOF Differ?

### 5.1. WAIT Waits for Replica Receipt; WAITAOF Waits for AOF fsync

Redis has offered **WAIT** since earlier versions:

~~~text
WAIT numreplicas timeout
~~~

**WAIT** waits for a number of replicas to confirm they received/applied the replication stream up to the connection's write offset. It does not require replicas to have **fsynced AOF** to disk.

**WAITAOF** waits for local and/or replicas to confirm **AOF fsync** up to the corresponding offset:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

| Criterion | **WAIT** | **WAITAOF** |
| --- | --- | --- |
| Redis Open Source version | Since **3.0.0** | Since **7.2.0** |
| Primary goal | Increase confidence writes were **received by replicas** | Increase confidence writes were **AOF fsynced** |
| Local parameter | None | **numlocal 0/1** |
| Replica parameter | Number of replicas to ACK replication | Number of replicas to ACK AOF fsync |
| Requires AOF? | **No** for replication receipt wait | **Yes** on nodes needing fsync confirmation |
| Return value | Single integer: replica count | Two integers: **[local, replica]** |
| Timeout 0 | Wait indefinitely | Wait indefinitely |
| Scoped to connection? | Yes | Yes |
| Makes Redis strongly consistent? | **No** | **No** |

### 5.2. A Replica ACK for WAIT Can Still Lose Data

Example:

~~~text
Primary SET event:1 accepted
Replica receives and applies in RAM
WAIT 1 1000 -> 1
Replica has not fsynced AOF yet
Simultaneous power loss -> no guarantee replica AOF holds the record
~~~

With `WAITAOF`, if required replicas have AOF enabled and confirm fsync, the result indicates **additional persistence durability** that `WAIT` does not verify. Of course, if all storage hardware fails or failover selects a replica lacking the data, updates can still be lost.

### 5.3. The Two Commands Are Not Interchangeable in Every Configuration

If the Redis primary **has AOF disabled**, you can still use **WAIT** to wait for replica replication ACKs; however, **WAITAOF numlocal=1** is invalid.

If a replica has a healthy replication link yet its own AOF is disabled, `WAIT` can count its ACK, whereas **WAITAOF cannot count that replica as having fsynced AOF**.

For Redis running only **RDB snapshots**, `WAITAOF` is not a command to "wait for the next snapshot to succeed." Checking RDB requires inspecting **`BGSAVE`/`LASTSAVE`/`INFO persistence`** appropriately—never simulate RDB confirmation via `WAITAOF`.

### 5.4. Should You Call WAIT and Then WAITAOF Sequentially?

In some setups, `WAITAOF` is already a stricter check across AOF-enabled nodes. Calling both can measure **replication ACK** and **fsync ACK** separately, though it adds wait time and complexity.

Choose based on goal:

- Need to know data reached some replicas: **WAIT**.
- Need to know local/replicas fsynced AOF: **WAITAOF**.
- Need both intermediate and final metrics: call both per policy, **keeping the same connection**, and measure latency.

Never deduce that if **`WAIT` returned 2**, **`WAITAOF` replicaCount is definitely 2 immediately**; replicas may not have fsynced yet.

## 6. Fsync, appendfsync, and Realistic Wait Times

### 6.1. Three appendfsync Modes

Redis AOF supports common policies:

~~~conf
appendonly yes
appendfsync always

# Or:
# appendfsync everysec
# appendfsync no
~~~

| Policy | Basic Behavior | Impact When Calling WAITAOF |
| --- | --- | --- |
| **always** | Redis requests very frequent AOF sync on writes | May ACK fsync closer to write time, at higher latency/disk cost |
| **everysec** | Redis proactively fsyncs periodically, roughly every second | `WAITAOF` may wait until the next fsync cycle |
| **no** | Does not proactively fsync per write/second like the other two; leaves flushing to OS/implementation | Do not expect `WAITAOF` to meet targets under tight timeouts; test on actual version/config |

**`WAITAOF` does not automatically switch `appendfsync` to `always`** and is not magic forcing slow disks to finish instantaneously. When fsync policy is slow or storage is saturated, the command can wait until timeout.

### 6.2. Realistic Timeout Selection Example

An app wants to wait for local plus one AOF-enabled replica:

~~~text
Redis appendfsync:  everysec
WAITAOF:           1 1 2500
Client timeout:    greater than total expected operation time
HTTP deadline:     aligned with endpoint p99 budget
~~~

**2,500 ms is purely illustrative**, not a recommended universal default. If disk p99 fsync exceeds 2,500 ms or replicas lag, targets will frequently be missed. Setting a 20-second deadline on every checkout request just to wait on AOF can degrade UX and exhaust connection pools.

Benchmark across **replica count, write throughput, payload size, fsync mode, network RTT, topology, and disk type**. You can apply different confirmation levels for non-critical caches versus critical business state.

### 6.3. WAITAOF Blocks the Calling Client, Not All of Redis Like Sync BGSAVE

`WAITAOF` is a **blocking command** in the sense that the calling connection may wait until confirmations arrive. Redis keeps serving requests from other connections normally; waiting does not acquire a global dataset mutex.

However, if too many concurrent requests call `WAITAOF`:

- Waiting connections accumulate, consuming pool slots.
- End-to-end latency rises.
- When replicas slow down, many requests wait until timeout together.
- Java apps can suffer thread starvation with synchronous clients and small pools.

Never use **timeout=0** on web endpoints lacking cancellation and unable to tolerate indefinite waits.

### 6.4. Fsync Acknowledgement Differs from Absolute Hardware Immunity

An fsync acknowledgement reflects Redis/the OS confirming synchronization up to that offset per protocol. It **cannot** rule out every failure mode such as lying disk controllers/firmware, simultaneous multi-drive failure, corruption, filesystem damage, accidental deletion, or failover electing a node lacking that offset.

Hence `WAITAOF` improves reliability in designed scenarios yet **is not proof of RPO=0 across every failure type**.

### 6.5. Remember the Cost of AOF Rewrite

**BGREWRITEAOF** can produce a new base AOF and incremental files in modern Redis designs. During rewrites, concurrent updates and I/O continue, increasing fsync latency, replica lag, and memory/disk pressure.

Monitor **INFO persistence**, free disk space, and fsync metrics to distinguish "no replicas available" from "replica exists but hasn't fsynced due to overloaded disk."

## 7. WAITAOF in Replication Topology: What Is Confirmed and What Is Not?

### 7.1. Asynchronous Replication Is the Starting Point

Redis replication is normally **asynchronous**. When the primary processes `SET`, it does not inherently wait for every replica before returning OK. Replicas track the replication stream and report processed progress; with `WAITAOF`, Redis also tracks **AOF fsynced** progress.

~~~mermaid
flowchart TB
    C["Java: SET + WAITAOF 1 2 2000"] --> P["Primary / local AOF"]
    P --> R1["Replica A / AOF"]
    P --> R2["Replica B / AOF"]
    P --> R3["Replica C / AOF"]
    R1 --> A["A confirms fsynced offset"]
    R2 --> B["B confirms fsynced offset"]
    R3 --> D["C may lag / not yet confirm"]
    A --> E["Primary counts 2 replicas meeting target"]
    B --> E
    E --> F["Returns [1,2] if local also meets target"]
~~~

Requesting **numreplicas=2** does not mean waiting for **every replica** if the cluster has three replicas and two already confirmed. It is a **count** requirement, not a named list of specific targets.

### 7.2. Does Not Pin Which Replica Is Promoted on Failover

Suppose primary P has three replicas A, B, and C:

~~~text
P writes event-42.
A and B fsync AOF.
C lags behind, hasn't received or hasn't fsynced yet.
WAITAOF 1 2 2000 -> [1,2].

A subsequent failure makes P/A/B unavailable;
only C remains available and is considered for promotion.
~~~

`WAITAOF` **met its confirmation requirement** when it replied. However, it **does not instruct failover to promote only A or B**, nor create a consensus commitment on the record. If a replica lacking the event is promoted under specific conditions, data confirmed on the other nodes may be absent on the new primary.

Leader election, quorum, and liveness rules in Cluster/Sentinel follow their own logic; **`WAITAOF` does not replace those rules**.

### 7.3. Local ACK Alone Does Not Protect Against Node/Volume Loss

~~~text
SET event-43 -> OK
WAITAOF 1 0 2000 -> [1,0]
Primary suffers total disk loss with no replicas/backups
~~~

When `WAITAOF` returned `[1,0]`, Redis had local AOF fsync confirmation. Yet when **the entire storage device** is lost, no file remains for recovery. **Replication, independent backups, and DR** remain necessary as required.

Similarly, replica AOFs can be affected together if hosted on the same rack, power zone, or shared storage array. ACK counts do not tell the application about the physical independence of failure domains.

### 7.4. WAIT/WAITAOF Do Not Preserve Pre-Bug History

If an application has a bug:

~~~text
SET balance:42 100
WAITAOF 1 2 2000 -> [1,2]
DEL balance:42      -- application/operator mistake
WAITAOF 1 2 2000 -> [1,2]
~~~

The second `WAITAOF` confirms that **the erroneous deletion was fsynced** across multiple nodes. It does not preserve an earlier version for arbitrary rollback.

Therefore, **replication + AOF acknowledgements do not replace backups with retention**, restricted delete permissions, and ability to rebuild from an authoritative source.

### 7.5. Weighing Required Replica Counts Against Availability

| Policy | Benefit | Trade-Off |
| --- | --- | --- |
| **1 local, 0 replicas** | Independent of replicas | Primary/disk loss can lose data if no other copy |
| **0 local, 1 replica** | Requires fsync copy on at least one replica | Primary not required to fsync; replica may be unavailable |
| **1 local, 1 replica** | Adds a remote fsync node beyond primary | Latency/timeout rate depends on replica |
| **1 local, 2 replicas** | More fsynced copies | Can reduce ACK target availability if one replica lags |

Choose thresholds per **SLO**, data goals, and how many replicas are actually serving. Never demand two replicas in a deployment that only has one replica and blame Redis for constant timeouts.

### 7.6. When Replicas Have Fsynced, Data May Still Diverge from SQL

A workflow:

~~~text
Redis SET reservation:42 confirmed
WAITAOF 1 1 2000 -> [1,1]
SQL INSERT reservation -> fails
~~~

The `WAITAOF` reply speaks solely to **AOF fsync of the Redis writes**. It does not make the SQL transaction succeed, roll back Redis, or guarantee another system processes an event.

When updating across Redis and SQL/payments, use **transactional outbox/inbox, idempotency, state machines, and reconciliation** at the authoritative source.

## 8. MULTI/EXEC, WATCH, and Lua: Where Does WAITAOF Belong?

### 8.1. Place WAITAOF After EXEC on the Same Connection

If multiple Redis commands must run as a transaction:

~~~text
Connection A:
    MULTI
    HSET order:{42}:state status paid
    INCR order:{42}:metrics
    EXEC
    WAITAOF 1 1 2000
~~~

This gives clean separation:

1. **`MULTI`/`EXEC`** groups commands to be queued and executed contiguously by Redis.
2. **Inspect `EXEC` results** to verify required commands succeeded.
3. **`WAITAOF` after `EXEC`**, on the same connection, waits for the required fsync confirmations.
4. **Evaluate both counts** before deciding the guarantee level returned to the caller.

If `EXEC` hits a runtime error like `WRONGTYPE` in one element, the other commands **may still have executed**. `WAITAOF` does not roll back or turn failed commands into successes. Handle business safety rules separately.

### 8.2. WAITAOF Inside MULTI Is Not a Blocking Barrier

Misleading pattern:

~~~text
MULTI
SET lab:wa:tx:status accepted
WAITAOF 1 1 2000
EXEC
~~~

Inside **`MULTI`/`EXEC`**, where blocking in the normal sense is disallowed, **`WAITAOF` does not wait for the target** and immediately returns whatever counts exist when executed. It **does not** mean that after `EXEC`, every operation achieved local + replica AOF fsync.

Thus, when genuine waiting is needed, place **`WAITAOF` after `EXEC`**, rather than queuing it inside the transaction just to save a round trip.

### 8.3. Lua Scripts and Redis Functions Are Not Places to Block on Fsync Either

Per Redis documentation, when `WAITAOF` is invoked in a **non-blocking context**, such as a script, it **does not block** and only returns current confirmation counts immediately.

Sensible pattern:

~~~text
Connection A:
    EVAL <script checking conditions and writing> ...
    // verify script returned valid business outcome
    WAITAOF 1 1 2000
    // verify local/replica confirmation counts
~~~

A Redis script executes atomically with respect to other Redis commands on that server, yet **runtime errors do not automatically roll back writes executed prior to the error**. `WAITAOF` only adds log confirmation waiting; it does not alter script atomicity semantics.

### 8.4. WATCH and Optimistic Locking

With **WATCH**, the app reads data and decides client-side:

~~~text
WATCH stock:{42}
GET stock:{42}
if stock >= requested:
    MULTI
    DECRBY stock:{42} requested
    EXEC
    if EXEC committed successfully:
        WAITAOF 1 1 2000
else:
    UNWATCH
~~~

Two things to remember:

- **`WATCH` + `GET` + `EXEC` must use the same connection**.
- **`EXEC` abort** differs from **`WAITAOF` timeout**: abort means the watched transaction did not commit, whereas `WAITAOF` timeout occurs **after writes executed** without confirming sufficient fsyncs.

If you only need to check and decrement stock in one step, a short Lua script can be simpler than `WATCH` with multiple round trips; afterward you can still call `WAITAOF` on the connection that executed the script.

### 8.5. Limits with Special Module/Script Propagation

Redis allows certain **modules or Lua scripts to produce changes propagated only to AOF without a matching replication stream**. `WAITAOF` documentation calls out special module propagation or **`redis.set_repl`** as **incompatible with how `WAITAOF` is currently implemented**, potentially leading to incorrect behavior.

Therefore:

1. If an app uses Redis modules or scripts that **alter propagation**, do not assume `WAITAOF` behaves just like a standard `SET`.
2. Test against the exact module/script/Redis version and review compatibility warnings.
3. For critical durability, prefer standard write behavior officially supported by Redis.

Never write an AOF-only script and use `WAITAOF` as evidence that replicas fsynced the corresponding writes.

## 9. Redis Cluster: Single-Shard Scope, Not Cluster-Wide

### 9.1. Each Key Write Belongs to One Hash Slot

Redis Cluster has **16,384 hash slots**. When Java executes:

~~~text
SET order:{42}:status paid
SET order:{43}:status paid
~~~

two keys with different hash tags **can belong to different slots/masters**. Calling `WAITAOF` on a connection to slot 42's primary **does not confirm the write on slot 43's other primary**.

~~~mermaid
flowchart TD
    A["Java Redis Cluster App"] --> B["SET order:{42}:status"]
    A --> C["SET order:{43}:status"]
    B --> P1["Primary shard 1"]
    C --> P2["Primary shard 2"]
    P1 --> W1["WAITAOF for write stream on shard 1"]
    P2 --> W2["WAITAOF for write stream on shard 2"]
    W1 --> R["Aggregate per-shard results in application"]
    W2 --> R
~~~

These are **two separate confirmations**, not one cluster-wide atomic transaction. If shard 1 meets its target and shard 2 times out, half of the cross-shard operation may have applied or fsynced while the other half remains uncertain.

### 9.2. Never Automatically Assume a Cluster-Aware Client Preserves Same-Connection for WAITAOF

A Cluster-aware Redis client can route **`SET keyA`** to node A, yet a keyless **`WAITAOF`** may take a different route/connection depending on library APIs. Because `WAITAOF` relies on **the write operation's connection context**, the design must confirm:

- Which primary and connection did the write command use?
- Was `WAITAOF` executed on **that exact primary connection**?
- On `MOVED`/`ASK`, did the client preserve the write marker it intends to wait on?
- Does any driver/proxy split connections or multiplex requests from multiple callers?

If high-level APIs do not guarantee this, use a **dedicated connection to the slot-owning node**, or an API explicitly supporting `WAITAOF` Cluster semantics in your version.

### 9.3. Hash Tags Solve Co-Location, Not All Durability Problems

~~~text
order:{concert-42}:stock
order:{concert-42}:reservation
~~~

Both keys share the **`{concert-42}`** hash tag and land in the same slot, permitting valid multi-key transactions/scripts. After commit, you can invoke `WAITAOF` on **that slot's primary**, provided the exact connection is preserved.

Putting every order into **`{all}`** just for easy transactions creates a **hot slot** and funnels all I/O and fdatasync work onto one master; balance load distribution against atomic scope size.

### 9.4. Resharding and Failover Between SET and WAITAOF

In Redis Cluster, slot ownership can change during resharding or failover. If a connection drops after `SET` but before `WAITAOF`:

~~~text
SET -> primary A returns OK
primary A or network fails
client reconnects to primary B
WAITAOF on new connection
~~~

`WAITAOF` on B **does not reconstruct the offset context of the prior `SET` on A**. Whether the write applied or survived durability during the disconnect must be verified via request IDs, business records, or reconciliation.

Never write **`catch (Exception) { redis.set(...); redis.waitAOF(...); }`** treating retries as safe for `INCR`, `XADD *`, or stock decrements lacking idempotency.

### 9.5. No Cluster-Wide Quorum from a Single [1,N] Array

A reply of **`[1,2]`** means **one local primary and two replicas associated with that write's context confirmed fsync**. It does **not** mean every primary in Redis Cluster fsynced or the whole cluster voted to commit a system-wide transaction.

When transactions truly span multiple shards or external systems needing strong consistency, use proper DB/business mechanisms: transactional outbox, idempotency, reconciliation, or systems supporting required multi-node atomic commits.

## 10. Java with Jedis: Writing and Waiting on WAITAOF Over One Connection

### 10.1. Why Choose a Direct Jedis Connection in the Example?

In Java you can use Lettuce or Jedis. The following example uses **Jedis 7.5.x** because **`waitAOF(long numLocal, long numReplicas, long timeout)`** is provided directly and returns **`KeyValue<Long, Long>`**.

The **`Jedis` instance** in the example holds a **single connection** within a try-with-resources block. This clearly illustrates the requirement that **`SET` and `WAITAOF` share the exact same connection**.

Do not share a single `Jedis` instance across threads without synchronization; in concurrent apps, manage pool/connection leases for the operation's lifecycle so connections never switch between write and `WAITAOF`.

### 10.2. Standalone Example: Requiring Local Fsync

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.util.KeyValue;

public final class RedisWaitAofExample {
    private static final String KEY = "lab:wa:java:state";

    private RedisWaitAofExample() {}

    public static void main(String[] args) {
        // Lab Redis primary at localhost:6385, AOF enabled.
        // connect timeout = 3000 ms; socket read timeout = 5000 ms.
        try (Jedis jedis = new Jedis("127.0.0.1", 6385, 3000, 5000)) {
            String reply = jedis.set(KEY, "accepted");
            if (!"OK".equals(reply)) {
                throw new IllegalStateException("SET was not accepted");
            }

            // Same Jedis object = same connection as SET call.
            KeyValue<Long, Long> ack = jedis.waitAOF(1, 0, 2500);
            long local = ack.getKey();
            long replicas = ack.getValue();

            System.out.printf("WAITAOF: local=%d replicas=%d%n",
                    local, replicas);

            if (local >= 1) {
                System.out.println("Required local AOF fsync confirmed");
            } else {
                // Do NOT conclude SET rolled back / never executed.
                System.err.println("Required fsync level not confirmed");
            }
        }
    }
}
~~~

With Redis **7.2+** and local AOF working well, the reply is normally **`[1,0]`**. The example requires a Jedis version featuring **`waitAOF`**, a lab Redis server on that port, and needs no replicas since **`numreplicas=0`**.

With a 2,500 ms Redis timeout, the client socket read timeout is set higher to reduce premature client disconnects. 5,000 ms is illustrative only; production must factor in network RTT, pool wait, HTTP deadlines, and command cancellation.

### 10.3. Waiting for Local and One Replica

When the lab has an AOF-enabled replica:

~~~java
// On the SAME Jedis connection that executed the write command.
KeyValue<Long, Long> ack = jedis.waitAOF(1, 1, 2500);
long local = ack.getKey();
long replicas = ack.getValue();

boolean levelReached = local >= 1 && replicas >= 1;
if (!levelReached) {
    // Write may still have executed in Redis.
    // Route to appropriate verification/reconciliation flow.
}
~~~

**Never** mistake **`getValue()`** for the value of the Redis key just set. Here **`KeyValue`** is the `WAITAOF` count pair: **`getKey()` = local count, `getValue()` = replica count**.

### 10.4. Results Must Be Modeled as Distinct States

An application should distinguish:

| Status | Known Facts |
| --- | --- |
| **WRITE_REJECTED** | Write command returned an error or failed contract |
| **WRITE_APPLIED_ACK_MET** | Write accepted and WAITAOF met required thresholds |
| **WRITE_APPLIED_ACK_SHORT** | Write accepted yet WAITAOF returned insufficient counts |
| **WRITE_OUTCOME_UNKNOWN** | Disconnect/timeout sending or receiving write reply; commit unknown |
| **DURABILITY_OUTCOME_UNKNOWN** | Write accepted yet client lost WAITAOF reply |

On **WRITE_APPLIED_ACK_SHORT**, never automatically re-run **`INCR`** or **`XADD *`**, as those can create duplicate effects. On **DURABILITY_OUTCOME_UNKNOWN**, fsync may still have succeeded after the client missed the reply.

### 10.5. With Connection Pools, Pin the Physical Connection

Structurally sound pattern:

~~~text
try (resource = pool.borrowConnection()) {
    resource.write(command)
    result = resource.waitAOF(local, replicas, timeout)
    check result
}
~~~

**Do not** implement two independent pool-using service methods assuming:

~~~text
orderRepository.saveRedis()     // pool may hand out connection A
durabilityService.waitForAof()  // pool may hand out connection B
~~~

Even with identical hostnames, connection context is not preserved. If using **Lettuce**, verify raw command APIs supporting `WAITAOF` on the **written `StatefulRedisConnection`** for your version, ensuring two-integer response decoding and accurate primary routing. Never invent a Lettuce method name solely from the Redis command name.

### 10.6. Do Not Pipeline WAITAOF Without Reading Results

You can reduce RTT by sending commands sequentially over a connection, yet **must read and inspect** replies:

~~~text
SET key value -> response OK
WAITAOF 1 1 2500 -> response [1,N]
~~~

If an app fire-and-forgets everything, it will not know whether the write returned `WRONGTYPE`/`READONLY`, `WAITAOF` fell short on replicas, or the connection dropped right after writing. **Pipelining does not replace durability confirmation contracts.**

## 11. redis-cli Practice: Confirming Local AOF

### 11.1. Prepare an Isolated Lab Redis

This lab does not touch production Redis. Run an isolated Redis **7.2+** container and use only **`lab:wa:`** keys:

~~~bash
# Docker example on Bash/WSL using localhost port 6385.
# Run only if container name and port are unused by other apps.
docker run -d --name lab-waitaof-primary \
  -p 127.0.0.1:6385:6379 \
  redis:7.4 redis-server \
  --appendonly yes --appendfsync everysec --save ""
~~~

Docker images/versions must be approved by your operations team. This container has no mounted volume in the example; **removing the container deletes data in its writable layer**, so use lab data only.

Verify:

~~~bash
docker exec lab-waitaof-primary redis-cli PING
docker exec lab-waitaof-primary redis-cli INFO server
docker exec lab-waitaof-primary redis-cli CONFIG GET appendonly
docker exec lab-waitaof-primary redis-cli INFO persistence
docker exec lab-waitaof-primary redis-cli INFO replication
~~~

Expected: `PONG`, AOF enabled, and primary role. Do not proceed if Redis reports **`unknown command WAITAOF`**, local AOF is off, or the container fails to start.

### 11.2. Use Interactive redis-cli to Preserve the Connection

Open **one** CLI session:

~~~bash
docker exec -it lab-waitaof-primary redis-cli
~~~

Inside that session, type in sequence:

~~~text
SET lab:wa:order:1 accepted
WAITAOF 1 0 2000
GET lab:wa:order:1
~~~

If local AOF fsyncs in time, `WAITAOF` returns two lines matching **`[1,0]`**; `GET` returns **accepted**. `GET` does not prove the AOF file is durable, whereas `[1,0]` confirms fsync per `WAITAOF` semantics.

**Important warning:** do not run `SET` via one `docker exec ... redis-cli SET ...` and `WAITAOF` via another `docker exec ... redis-cli WAITAOF ...`, because two CLI processes use two **separate connections**.

### 11.3. Without Replicas, Requiring One Replica Will Fail

In **the same interactive `redis-cli` session**, try:

~~~text
SET lab:wa:order:2 accepted
WAITAOF 1 1 500
~~~

On a primary with no replicas, the result may be **`[1,0]`** if local fsynced before returning. Even though local succeeded, **`replicaCount=0`** means the **1 local + 1 replica** target was not met.

Observe: Redis still keeps `order:2` in RAM. `WAITAOF` missing its ACK target does not delete keys automatically.

### 11.4. Verify That timeout=0 Risks Indefinite Waiting

Never run **`WAITAOF 1 1 0`** on a primary with no replicas inside a CLI session shared with other lab tasks: it can **wait indefinitely**. Only test it in an isolated setup with a cancellation plan or an eligible replica attached.

### 11.5. Distinguish AOF and RDB with Another Instance

If using only RDB without AOF, e.g.:

~~~conf
save 60 1
appendonly no
~~~

then **`WAITAOF 1 0 2000` is invalid** because `numlocal=1` requires local AOF. That does not mean the instance holds no RAM data or cannot `BGSAVE`; it simply lacks the local AOF fsync mechanism `WAITAOF` confirms.

Never toggle **`appendonly no`** on a running primary holding real business data just to reproduce this error; use a separate Redis container to test it.

### 11.6. Record Observations

| Test Case | Expected | Must Verify |
| --- | --- | --- |
| **SET + WAITAOF 1 0 2000** | Usually [1,0] | Same connection, local AOF enabled |
| **SET + WAITAOF 1 1 500** with no replicas | Target unmet, replica count 0 | SET is not rolled back |
| **WAITAOF 1 0 ...** with local AOF off | Redis error | Never coerce error to [0,0] |
| **WAITAOF ... 0** lacking replicas | Can wait forever | Use timeouts/cancellation |
| **WAITAOF inside MULTI** | Does not block like standalone call | Move command after EXEC |

Do not extrapolate lab timing on a local container as an fsync latency promise for Redis Cloud, production Cluster, or different disks.

## 12. Extended Practice: Primary and One Replica Both Running AOF

### 12.1. Create a Dedicated Lab Docker Network

Keep the **lab-waitaof-primary** container from Section 11 and create an **isolated Docker network** so the replica resolves the primary via internal DNS:

~~~bash
# Run only if these Docker names are not used by another environment.
docker network create lab-waitaof-net
docker network connect lab-waitaof-net lab-waitaof-primary
~~~

There is no need to expose the replica's port to the host for this lab; we will use `docker exec` directly into the container.

### 12.2. Start an AOF-Enabled Replica

~~~bash
docker run -d --name lab-waitaof-replica \
  --network lab-waitaof-net \
  redis:7.4 redis-server \
  --replicaof lab-waitaof-primary 6379 \
  --appendonly yes --appendfsync everysec --save ""
~~~

This is a **one primary, one replica** learning setup without Sentinel or automatic failover. If the replica has not caught up or full sync is still running, `WAITAOF` can time out—which is worth observing.

Inspect both nodes:

~~~bash
docker exec lab-waitaof-primary redis-cli INFO replication
docker exec lab-waitaof-replica redis-cli INFO replication
docker exec lab-waitaof-primary redis-cli CONFIG GET appendonly
docker exec lab-waitaof-replica redis-cli CONFIG GET appendonly
docker exec lab-waitaof-replica redis-cli INFO persistence
~~~

Wait for the replica to report **role:slave** (Redis field name) and **master_link_status:up**, and the primary to show one online replica in `INFO replication`; never assume a running container means replication is ready.

### 12.3. Confirming Local and Replica

Open an **interactive `redis-cli`** session on the primary:

~~~bash
docker exec -it lab-waitaof-primary redis-cli
~~~

Type:

~~~text
SET lab:wa:order:3 accepted
WAITAOF 1 1 3000
~~~

Once both primary and replica fsync the write offset before deadline, expected output is **`[1,1]`**. If you see **`[1,0]`**, the replica may not have received/fsynced in time, AOF errored, or replication is not ready. Check `INFO replication` and `INFO persistence` instead of blindly resending `SET`.

### 12.4. Simulating an Unattainable Threshold

Inside **the same open primary session**, try:

~~~text
SET lab:wa:order:4 accepted
WAITAOF 1 2 700
~~~

The lab has only one replica. Because **2 replicas** are requested, the target cannot be reached in this topology, so after timeout the returned pair is typically **`[1,1]`** once primary and replica fsync. Regardless of local/replica confirmations, **`replicaCount < 2`** remains unmet.

Next, you can read:

~~~text
GET lab:wa:order:4
~~~

In most cases the key still exists; **`WAITAOF` timeout does not delete or roll back `SET`**.

### 12.5. Distinguishing WAIT and WAITAOF Directly in the Lab

Type on primary:

~~~text
SET lab:wa:order:5 accepted
WAIT 1 1000
WAITAOF 1 1 3000
~~~

**`WAIT`** returns **one number** for replicas that ACKed replication, whereas `WAITAOF` returns **two numbers**, where the replica count is those that ACKed **AOF fsync**. Even when both complete fast on small writes, their confirmation semantics differ.

If a replica disables AOF, `WAIT` can still reach 1 replica while `WAITAOF` cannot count that replica as having fsynced AOF. To observe that case, spin up **another lab replica configured with AOF off**; never turn off AOF on a replica holding important data.

### 12.6. Never Test Real Failover Without Copies of Important Data

For advanced failure-simulation practice:

- Use **lab keys only**, with zero user data.
- Record `SET`/`WAITAOF` timestamps, ACK counts, and offsets before the fault.
- Note that **`docker stop/restart`** generally differs from sudden power loss.
- Never promote a replica and declare failover lossless from one lucky test run.
- Re-read both primary/replica upon recovery and reconcile confirmed request IDs.

The goal is to **verify guarantee boundaries**, not corrupt data or break AOF files just to prove a hunch.

### 12.7. Clean Up Within Lab Scope

After finishing and closing the interactive `redis-cli` session:

~~~bash
# Remove only the two containers and network created for this lesson.
docker rm -f lab-waitaof-replica lab-waitaof-primary
docker network rm lab-waitaof-net
~~~

Never run `FLUSHALL`/`FLUSHDB` on shared Redis instances. If Docker reports other endpoints attached to the network, verify ownership before deleting; never force-remove containers outside the lab.

### 12.8. Summary of Expected Outcomes

| Test | Prerequisites Met? | Expected |
| --- | --- | --- |
| Local AOF, no replica, **WAITAOF 1 0 2000** | Local AOF exists | Usually **[1,0]** |
| No replica, **WAITAOF 1 1 500** | Missing replica | Target unmet |
| One AOF replica online, **WAITAOF 1 1 3000** | Local + replica properly configured | Usually **[1,1]** |
| One replica, requesting **WAITAOF 1 2 700** | Insufficient replicas | Target unmet |
| Local AOF off, **WAITAOF 1 0 ...** | Missing mandatory prerequisite | Redis error |
| Calling WAITAOF on replica | Wrong role | Redis error |

Exact responses vary with fsync timing and load. **Practice is only valuable when analyzing actual returned counts, not memorizing one array expecting it to hold always.**

## 13. Failures and Correctness: Never Equate ACKs with Business Safety

### 13.1. Write Succeeds Yet WAITAOF Lacks ACKs

Scenario:

~~~text
INCR bookings:accepted -> 51
WAITAOF 1 1 1000 -> [1,0]
~~~

If the HTTP server treats `[1,0]` as "booking failed, retry request from scratch," the client may run **`INCR` a second time**, pushing bookings to 52. `WAITAOF` does not undo `INCR` and provides no idempotency.

Define a stable **request ID** and atomic result storage with the business operation:

~~~text
requestId=booking-abc
    -> check if requestId already has a stored result
    -> update state once per business rules
    -> store marker/result in same atomic scope
    -> WAITAOF waits for log confirmations
    -> if ACKs fall short, return reconciliation-needed status
~~~

If the operation ran yet ACKs fell short, retries should **look up the already processed state** rather than re-executing side effects.

### 13.2. Client Disconnects Before Receiving SET Reply

~~~text
Client sends SET/INCR
Redis may have executed it
Network drops before client receives reply
Client reconnects
~~~

In this case, it is **unknown** whether the write ran. Calling `WAITAOF` on the new connection cannot confirm the lost connection's write offset. With a **fixed `SET`**, idempotent retry might be considered per contract, whereas **`INCR`, `LPUSH`, `XADD *`**, and stock decrements require deduplication.

### 13.3. Client Disconnects After Receiving SET Reply, During WAITAOF

~~~text
SET -> OK
WAITAOF sent
Client times out / disconnects
~~~

`SET` was confirmed by the primary, yet the app does not know whether `WAITAOF` met its target before or after disconnect. It cannot label it "definitely not fsynced" merely because no reply arrived.

Appropriate policies typically:

- Record **WRITE_APPLIED_DURABILITY_UNKNOWN**.
- Avoid retrying raw non-idempotent write operations.
- For critical data, inspect request IDs and the authoritative source/log designed for reconciliation.
- If still on a live connection and calling `WAITAOF` again, verify the offset/connection scope; once reconnected, never assume the same context carries over.

### 13.4. Failures Even After WAITAOF Returns [1,1]

Even when **WAITAOF 1 1** returns **[1,1]**:

- Primary and replica disks can fail or be wiped together.
- Failover might elect a third node lacking the record.
- Replication/persistence on uncounted nodes may diverge.
- A buggy write command is still fsynced faithfully.
- SQL databases or external APIs are not guaranteed updated.

This is why you must **define a failure model** when stating data-safety levels. "At least one replica fsynced" is a verifiable claim; "data loss is impossible" is a different claim that cannot be deduced from `WAITAOF` alone.

### 13.5. Never Treat Replica ACKs as Backups

Replicas mirror active state, including propagated accidental deletions. Replica AOFs faithfully log that logical bug. Backups require **retention, independent copies, restore procedures, restricted permissions, and recovery drills**.

When Redis is a cache rebuildable from a database, `WAITAOF` may be unnecessary on every cache write. When Redis holds critical data, `WAITAOF` serves as an **additional confirmation tier**, not a replacement for backups and recovery plans.

### 13.6. Decision Table for Lost Replies or Insufficient ACKs

| Case | Known for Certain | Must Not Infer | What to Do |
| --- | --- | --- | --- |
| SET returns OK, WAITAOF meets target | Redis processed SET; nodes reported target fsync | Immune to all failovers/disk losses | Return contract ACK level, record metric |
| SET returns OK, WAITAOF below target | SET was processed | SET rolled back or replica will never get it | Short-ACK status, reconcile |
| SET reply lost | Insufficient evidence to decide | SET definitely did not execute | Check request ID / source of truth |
| WAITAOF reply lost | Write may already be confirmed earlier | WAITAOF definitely failed | Reconcile, do not blindly retry write |
| Redis returns WAITAOF error | No fsync level confirmed by this call | Prior writes all corrupted | Check config, ACLs, role, server logs |
| Redis failover after ACK | Reported node count fsynced | New primary definitely holds offset | Inspect promoted replica, reconcile and DR |
| SQL commit fails after WAITAOF | Redis met corresponding fsync level | SQL also committed | Compensate / state machine / outbox |

### 13.7. Do Not Verify Durability by Reading GET on a Replica

Even if **`GET`** on a replica returns the newly written value, that only shows the replica serves that state at read time. It **does not prove AOF was fsynced**. Likewise, if primary accepted `SET` yet replica `GET` misses it, that alone does not prove local AOF failed to fsync.

When specifically confirming AOF fsync, use **`WAITAOF`** in proper scope and inspect counts; when business logic needs consistent reads, design separate read/distribution policies.

## 14. Observability, Performance, Testing, and Diagnostics

### 14.1. Monitor All Three Layers: Writes, Replication, and AOF Fsync

"WAITAOF is slow" does not reveal where the bottleneck lies:

1. **Application layer:** did Java receive `SET`/`EXEC` success? Was the connection preserved? Are Jedis timeouts aligned?
2. **Replication layer:** are enough replicas online, caught up with the write stream, and over stable networking?
3. **Persistence layer:** is AOF enabled on required nodes, does disk have free space, and are fsyncs lagging or failing?

~~~bash
# Inspect only on instances/endpoints where authorized.
redis-cli -p 6379 INFO server
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO clients
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 CONFIG GET appendfsync
redis-cli -p 6379 SLOWLOG GET 10
~~~

These commands may be restricted in managed services or ACLs. If unauthorized, use approved dashboards/telemetry rather than elevating application client permissions just to observe.

### 14.2. Useful Redis Metrics

| Group | Common Metric / Tool | Purpose |
| --- | --- | --- |
| Role and topology | **INFO replication** / role, connected_slaves | Confirm primary and attached replica counts |
| Offset | **master_repl_offset**, replica offsets | Gauge approximate replication lag |
| AOF active | **aof_enabled**, CONFIG GET appendonly | Verify local/replica AOF prerequisite |
| AOF write errors | **aof_last_write_status** | Detect persistence errors |
| Slow fsync | **aof_delayed_fsync** and version-specific fsync stats | Detect disk/fsync saturation |
| Rewrite | **aof_rewrite_in_progress**, aof_last_bgrewrite_status | Monitor AOF rewrite load and errors |
| Memory/buffers | **INFO memory**, **INFO clients** | Detect accumulating waiting clients or overload |
| Slow commands | **SLOWLOG**, **LATENCY** if configured | Assist server-side latency analysis |
| Java errors | Timeout/connection exceptions, reply parse errors | Diagnose partial successes |

Exact field names and precision depend on **Redis version** and infrastructure. Some `INFO` values describe only the local node rather than all of Redis Cluster.

### 14.3. Application Metrics to Collect Yourself

Metrics directly tied to SLOs:

| Metric | Suggested Labels |
| --- | --- |
| **WAITAOF latency p50/p95/p99** | requiredLocal, requiredReplicas, service, node |
| **ACK_MET rate** | Confirmation policy, endpoint |
| **ACK_SHORT rate** | Local shortfall / replica shortfall, timeout bucket |
| **WAITAOF error rate** | unknown-command, NOPERM, AOF-off, replica-target, network |
| **Unknown outcome rate** | Post-SET, post-WAITAOF |
| **Replica count returned** | 0/1/2/3..., not merely true/false |
| **Number of blocked connections** | Pool/worker role, slot primary |
| **AOF fsync latency / disk utilization** | Node/disk/failure domain |
| **Reconciliation pending** | Request IDs awaiting verification, backlog age |

Never emit **sensitive key values, tokens, or request bodies** directly into metric labels: high cardinality explodes memory and risks data leaks. Put request IDs in protected logs/traces, not Prometheus labels.

### 14.4. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **ERR unknown command WAITAOF** | Server older than 7.2 or unsupported endpoint | Check Redis version/provider |
| **NOPERM/NOAUTH** | Missing ACL permission | Grant proper command permissions and authenticate |
| **WAITAOF on replica errors** | Connected to read-only replica | Use primary for exact slot/endpoint |
| **numlocal=1 while appendonly off** | Primary has AOF disabled | Adjust operational config in authorized environments; never toggle on live prod data carelessly |
| **replicaCount always 0** | No replicas, replica AOF off, broken link, or no fsync | Check INFO replication/persistence on both |
| **localCount=0 when local required** | AOF not fsynced yet, disk error, or command unconfirmed | Check fsync/disk/AOF and timeout |
| **[1,0] after timeout** | Local achieved, replica fell short | Do not retry raw write; reconcile |
| **WAITAOF inside MULTI returns immediately** | Context forbids blocking | Move command after EXEC |
| **Java gets ACK for wrong write** | Two calls didn't share connection/node | Pin connection of primary that wrote |
| **WAITAOF times out yet GET sees key** | Write applied, fsync target unmet | Separate applied state from durability level |
| **Client times out before Redis timeout** | `soTimeout`/deadline too short | Align timeouts with API budget |
| **High latency during rewrite** | Disk I/O/fork/CoW or replica lag | Monitor rewrites and disk; benchmark |
| **MOVED/ASK between write and wait** | Slot migrated / topology changed | Cluster-aware routing, idempotency; never assume offset |
| **ACK target met yet failover loses data** | Elected replica lacked write or infra failed | Review failure model, compensate/DR |

### 14.5. A Valid Benchmark Plan

Run benchmarks in a lab matching production Redis version and similar storage:

1. Pick representative **SET/HSET/INCR** mixes, payload sizes, and write rates.
2. Measure baseline without `WAITAOF`.
3. Measure **`WAITAOF 1 0`** with local AOF `everysec`.
4. Measure **`WAITAOF 1 1`** with one AOF-enabled replica.
5. Increase required replicas only when topology actually provides them.
6. Repeat at low/medium/high write loads, during AOF rewrites, and under replica lag.
7. Collect p50/p95/p99, `ACK_SHORT`, timeouts, disk I/O, replica lag, and waiting connections.
8. Run controlled failover drills and reconcile reported ACKed request IDs.

Never take **unconfirmed `redis-benchmark` ops/s without `WAITAOF`** as expected throughput for a checkout API waiting on local and two-replica fsyncs; each policy carries distinct wait paths and costs.

### 14.6. Choosing Policies per Workload

| Workload | Worth Considering WAITAOF? | Notes |
| --- | --- | --- |
| **Cache-aside** backed by database | Usually unnecessary per cache SET | Can rebuild on cache loss |
| **Short sessions**, user can re-login | Depends on UX and RPO | Weigh latency vs. availability |
| **Non-critical telemetry counters** | Rarely needed per INCR | Can batch or aggregate |
| **Reservation state changes** | May warrant higher ACK tier | Still needs idempotency and source of truth |
| **Critical Redis Streams events** | May warrant fsync ACK per group needs | `XADD` retries need dedup; consumers must be idempotent |
| **Short-lived distributed locks** | Does not solve lock safety alone | Leases/fencing/failover are separate problems |
| **Payments / financial ledgers** | Never use as sole guarantee | Database transactions, outbox, idempotency |

If added wait latency or reduced availability during replica outages is unacceptable, design **pending states or asynchronous processing** rather than forcing every HTTP request to block indefinitely.

## 15. Checklist, Self-Check Questions, and References

### 15.1. WAITAOF Implementation Checklist

| Question | Condition to Verify |
| --- | --- |
| Does the server support it? | **Redis 7.2+**, endpoint supports WAITAOF |
| Does the client have permission? | ACLs for write commands and WAITAOF |
| What is the target node? | **Primary** owning the write scope |
| Is local AOF enabled? | Mandatory when **numlocal=1** |
| Is replica AOF active? | At least **numreplicas** replicas capable of fsync |
| Do write and WAITAOF share connection? | Pin physical connection and offset context |
| Any transactions/scripts? | Place WAITAOF **after EXEC/EVAL**, never wait inside |
| Redis Cluster? | Exact slot primary; never claim Cluster-wide ACK |
| Timeouts aligned? | Redis timeout, `soTimeout`, HTTP deadline, p99 storage |
| Parsing reply accurately? | **localCount >= numlocal** and **replicaCount >= numreplicas** |
| What when target unmet? | Return `ACK_SHORT`/pending; never invent rollback |
| What when reply is lost? | Unknown outcome + request ID and reconciliation |
| Are write retries safe? | `INCR`/`XADD`/decrements properly deduplicated |
| How does failover interact? | Review topology, promoted replica, RPO, and DR |
| Independent backups exist? | AOF/replication ACKs do not replace snapshots/history |
| Tested under real faults? | Crashes, fsync lag, offline replicas, resharding |
| Latency and errors monitored? | Metrics for ACK levels, disk, replicas, blocked connections |

### 15.2. Dangerous Misconceptions

| Wrong Belief | Accurate Understanding |
| --- | --- |
| "`SET OK` means AOF fsynced." | `SET` ACK does not prove fsync; needs explicit policy/confirmation. |
| "`WAIT` and `WAITAOF` are two names for one command." | `WAIT` waits for replication ACKs; `WAITAOF` waits for AOF fsync ACKs. |
| "`WAITAOF` returns a single boolean." | Returns a **two-integer array** `[local, replica]`. |
| "`numlocal=0` prevents local fsync completely." | Only drops the mandatory local check; does not forbid fsync. |
| "`numreplicas=2` means two specific replicas A and B." | It is a count requirement, not named identity selection. |
| "`WAITAOF 1 0` works with RDB-only persistence." | `numlocal=1` requires local AOF. |
| "Redis replicas can also call `WAITAOF` instead of primary." | Cannot be used on replica instances. |
| "`timeout=0` means do not wait." | **0 means wait indefinitely**. |
| "`WAITAOF [1,0]` after timeout means `SET` rolled back." | Write may have applied; replicas fell short of confirmation. |
| "Two consecutive `redis-cli` commands share one connection." | Each CLI process normally opens a new connection. |
| "`WAITAOF` inside `MULTI` waits for ACKs." | Does not block inside transactions or scripts. |
| "`WAITAOF` gives `MULTI` runtime rollback." | Does not alter transaction error semantics. |
| "`WAITAOF [1,2]` is a cluster-wide quorum in Redis Cluster." | Scoped strictly to the write connection's primary/replicas. |
| "If a replica fsynced, failover will definitely pick it." | `WAITAOF` does not govern election/promotion. |
| "Meeting ACKs means SQL/payment data also committed." | Confirms Redis AOF only, not external systems. |
| "Meeting ACKs replaces backups." | Accidental deletes and shared-domain losses still need backups/DR. |
| "On `WAITAOF` timeout, just retry `INCR`." | Risks double processing; requires idempotency. |
| "Cluster-aware clients always pin `WAITAOF` to the right connection." | Must verify API routing and connection context. |

### 15.3. Self-Check Questions

1. Which Redis Open Source version introduced **WAITAOF**?
2. How many arguments does `WAITAOF` take? What unit is `timeout`?
3. Why cannot **numlocal=1** be used when the primary runs only RDB?
4. Can `WAITAOF` be invoked on a replica?
5. What does **WAITAOF 1 2 2500** require?
6. Does a **[1,1]** reply meet the target of question 5?
7. If **WAITAOF 0 1** returns **[1,1]**, is that abnormal?
8. Why does `SET` on connection A and `WAITAOF` on B fail to confirm A's write offset?
9. How does **WAIT 1 2000** differ from **WAITAOF 0 1 2000**?
10. When `WAITAOF` times out and returns **[1,0]**, can you conclude `SET` never ran?
11. Why should you not call `WAITAOF` inside **`MULTI`** expecting it to wait on fsync?
12. If a Lua script runs writes, where should `WAITAOF` be placed?
13. How does AOF **`appendfsync everysec`** affect `WAITAOF` duration?
14. When a replica has a healthy replication link yet AOF disabled, can `WAIT` succeed? What about `WAITAOF`?
15. Why does `WAITAOF` on one slot's primary not confirm writes on another slot's primary?
16. If a primary was ACKed by two replicas yet failover elects a third replica, what can happen?
17. Why does `WAITAOF` not solve **`INCR` retried after timeout**?
18. In Jedis, which two fields must be read from **`KeyValue<Long,Long>`**?
19. Which metrics should be monitored to distinguish slow disk fsync from missing replicas?
20. Design an HTTP response strategy when Redis processed the write yet `WAITAOF` returned insufficient ACKs.

### 15.4. Short Answer Key

1. **Redis 7.2.0**.
2. Three: **numlocal**, **numreplicas**, **timeout**; timeout is in **milliseconds**.
3. Because local AOF is disabled; there is no local AOF fsync to confirm.
4. **No**, use on primary.
5. Local primary and at least two replicas fsynced up to the connection's write offset within 2,500 ms.
6. **No**, one replica short.
7. **No**; `numlocal=0` only omits the local requirement—local may still fsync and report 1.
8. `WAITAOF` tracks write offsets per **connection**.
9. `WAIT` confirms replicas received replication; `WAITAOF` confirms replicas **fsynced AOF**.
10. **No**; the write that returned OK may still have been applied.
11. Non-blocking context; `WAITAOF` returns current counts immediately.
12. **After `EVAL`/`EVALSHA`/`FCALL`** on the write connection, once script output is verified valid.
13. May wait for the next fsync cycle; latency depends on I/O and load.
14. `WAIT` can achieve replication ACK; `WAITAOF` does not count a replica without AOF fsync.
15. Each primary has its own write stream/connection offset; no Cluster-wide transaction exists.
16. The new node may lack updates confirmed on the other two nodes.
17. `WAITAOF` does not link business operations to request IDs and provides no idempotency.
18. **`getKey()` = localCount**, **`getValue()` = replicaCount**.
19. `INFO replication`, `INFO persistence`, AOF status/fsync, disk latency, offsets, and `ACK_SHORT`.
20. Status indicating **write applied with unconfirmed durability level**, paired with request ID and verification/reconciliation path; never retry non-idempotent commands.

### 15.5. Design Exercise

A Java system receives **POST /reservations** with **requestId**, **concertId**, and **quantity**. Redis Cluster holds inventory and booking state; each primary has one or two replicas. Requirements: every valid stock decrement must process at most once, stock must never drop below 0, and when possible return **CONFIRMED** only if `WAITAOF` reaches **local=1, replicaCount>=1**.

Describe:

1. Key design / hash tags so inventory and the idempotency marker share the same slot when needed for transactions.
2. Lua/Redis Function or `WATCH`/`MULTI`/`EXEC` to check and decrement stock.
3. How to **preserve the exact connection** from the write through `WAITAOF` on that slot's primary.
4. Primary and replica AOF settings, timeouts, and HTTP deadlines.
5. Return states when a valid write achieves only **[1,0]** or loses its reply.
6. Failover testing when the promoted replica was not among the ACKed group.
7. Metrics, business rollback/compensation approach, and independent backup/DR mechanisms.

The required correctness cannot be achieved merely by pairing **`INCR` + `WAITAOF`** without a request ID, nor by attempting to treat two independent primaries as a single transaction by calling `WAITAOF` twice and calling it atomic.

### 15.6. Official References

- [Redis WAITAOF — syntax, usage conditions, return counts, and limits](https://redis.io/docs/latest/commands/waitaof/)
- [Redis WAIT — replication confirmation and connection scope](https://redis.io/docs/latest/commands/wait/)
- [Redis Persistence — AOF, fsync, and rewrite](https://redis.io/docs/latest/management/persistence/)
- [Jedis ServerCommands — waitAOF API and result types](https://javadoc.io/static/redis.clients/jedis/7.5.3/redis/clients/jedis/commands/ServerCommands.html)

**Conclusion:** **`WAITAOF` waits for confirmation that prior writes on the same Redis connection have been fsynced to the AOF of the local primary and/or a sufficient number of replicas**. Use it only when Redis version, node role, AOF, ACL permissions, and routing prerequisites hold. Applications must read **both counts**, distinguish timeout from failed writes, invoke `WAITAOF` **after** `EXEC`/`EVAL` rather than inside non-blocking contexts, and never treat `[1,N]` as a zero-data-loss promise across every failover. When pairing Redis replication with Java, preserve connection context, use request IDs/idempotency, monitor AOF/replica lag, and maintain independent backups and DR.
