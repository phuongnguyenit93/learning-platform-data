# Disconnecting Before or After EXEC and Indeterminate Outcomes in Redis

In Redis, **MULTI/EXEC** allows queuing multiple commands into a transaction and asking the server to run them consecutively without other clients' commands interleaving. This solves part of the concurrency problem, yet does not solve network failures on its own. When a client sends **EXEC** and loses its connection, the hardest question is not "can it reconnect?", but **"did Redis execute the transaction or not?"**.

This situation has direct consequences for non-idempotent commands such as **INCRBY**, **DECRBY**, **LPUSH**, **XADD \***, simulated balance updates, sequence allocation, or recording business events. If the client blindly resends the transaction after a timeout, the exact same side effect can happen twice. If the client treats the timeout as guaranteed failure and skips reconciliation, application state can drift out of sync with Redis.

This lesson belongs to the **Transactions and Concurrency** chapter of the Redis module. It analyzes the exact boundaries of **MULTI/EXEC, WATCH, network timeouts, retries, idempotency, Redis Cluster, replication, persistence, and Java clients**, building a verifiable recovery workflow instead of guessing from exceptions.

## 1. Learning Objectives

After this lesson, the reader can:

1. Distinguish **a command that was QUEUED** from **a command that was executed by EXEC**.
2. State clearly the three scenarios: **disconnecting before sending EXEC**, **while sending EXEC**, and **after Redis executed it but before the client received the reply**.
3. Explain why a **client-side timeout** is not proof the server canceled the transaction.
4. Distinguish **atomic execution**, **result observability**, **durability**, and **business-level exactly-once**.
5. Choose safe retry strategies for idempotent vs. non-idempotent commands.
6. Design **request IDs**, processing markers, or authoritative sources of truth to reconcile after indeterminate outcomes.
7. Identify the roles of WATCH, connection pooling, Java/Lettuce, Redis Cluster, and failover.
8. Run fault-injection tests in local/staging Redis to verify the application never duplicates side effects.

One guiding principle throughout: **not receiving an EXEC reply does not mean EXEC did not run**.

## 2. What Does MULTI/EXEC Truly Guarantee?

Basic syntax:

~~~redis
MULTI
command1
command2
EXEC
~~~

Example incrementing two counters in a transaction:

~~~bash
redis-cli
127.0.0.1:6379> MULTI
OK
127.0.0.1:6379> INCRBY lab:tx:orders 1
QUEUED
127.0.0.1:6379> INCRBY lab:tx:events 1
QUEUED
127.0.0.1:6379> EXEC
1) (integer) 1
2) (integer) 1
~~~

Prompts and replies are illustrative. On an empty test Redis instance, each counter is initialized when `INCRBY` executes.

**MULTI** begins transaction mode on the current connection. Subsequent commands are normally **queued**; the server returns **QUEUED** instead of applying command effects immediately. **EXEC** requests running the entire queue in order.

### 2.1. Atomic Execution and Isolation

Redis executes a transaction's command sequence in order on the primary, without interleaving other clients' commands among commands inside that EXEC. Other clients do not observe intermediate states caused by out-of-transaction commands interleaving.

**However, atomic execution does not mean rollback like a full ACID database.** One command in EXEC can error at runtime while other commands still execute. Redis does not automatically undo prior successful writes.

### 2.2. QUEUED Does Not Mean Committed

~~~redis
MULTI
INCR lab:tx:counter
~~~

Without **EXEC**, the server has merely queued the INCR inside the connection's transaction. Reading the counter over another connection will not show an increment from that QUEUED command.

If the connection closes before EXEC is actually processed, the queued transaction is dropped without executing the QUEUED mutations.

### 2.3. EXEC Does Not Guarantee Data Survives Every Failure

An EXEC completing on the primary does not automatically mean:

- All replicas have received and saved the changes.
- AOF has fsynced to disk at the desired durability level.
- External business databases have committed.
- The client definitely received the result.
- The transaction can be safely replayed automatically after a timeout.

Separate **atomic execution**, **observable reply**, **replication/persistence**, and **business effect**.

## 3. Three Disconnection Moments to Distinguish

Consider a transaction with two commands:

~~~redis
MULTI
INCRBY lab:tx:counter 10
LPUSH lab:tx:audit "applied-10"
EXEC
~~~

Assume both keys have the right types and no other commands are interfering.

| Disconnect Timing | What the Client Knows for Certain | Might Data Have Been Written? |
| --- | --- | --- |
| After MULTI/QUEUED, **definitely before sending EXEC** | Server was never asked to run the queue | **No**, for commands that were only QUEUED |
| While sending EXEC or uncertain whether it reached server | Client does not know whether Redis received EXEC | **Possibly yes or no** |
| Redis received and processed EXEC, reply lost on network | Client sees no result; server may have executed | **Yes**, and possibly completed |
| Client received complete EXEC reply array | Knows server processed transaction and has each command result | **Yes**, per replies, though durability is separate |
| Client received EXEC aborted by WATCH | Knows transaction did not run under that WATCH condition | **No** for QUEUED commands in the aborted EXEC |

**The phrase "before EXEC" must be interpreted accurately.** If application code has not called `exec()`, yet the driver already buffered/replayed commands or another thread shared the connection, you cannot infer safety from source line position alone. What matters is **whether EXEC was actually emitted and processed on the connection**.

## 4. Timeline: Disconnecting Before EXEC Reaches Redis

A clear case:

~~~text
Client                              Redis primary
  |                                    |
  |---- MULTI ------------------------>|
  |<--- OK ----------------------------|
  |---- INCRBY counter 10 ------------>|
  |<--- QUEUED ------------------------|
  |---- LPUSH audit event ------------>|
  |<--- QUEUED ------------------------|
  |                                    |
  X  Connection closed                 |
                                       |
                              Discard transaction queue
                              of closed connection
~~~

**Critical condition:** there is definitive proof that **EXEC was never sent / never processed by Redis**.

In that case, commands queued after MULTI **did not execute**. Redis drops transaction state when the connection closes. The client can begin a new transaction if business rules allow and it has confirmed no independent pre-MULTI commands caused unwanted effects.

### 4.1. Things Not to Say

Do not say:

- "Redis automatically rolled back the written commands." Here the commands **were never written**, as they were only QUEUED.
- "Nothing before the network drop ran." Commands **executed before MULTI** may have run.
- "Just send DISCARD on a new connection." A new connection does not carry the old transaction queue; DISCARD on it will not cancel any transaction whose EXEC was sent on the old connection.

### 4.2. When an Exception Occurs at the QUEUED Step

If the client catches an error while sending the second command in the transaction, code may know it has not yet called EXEC at the application layer. Before declaring a retry safe, verify that the driver **did not automatically emit EXEC**, does not improperly reuse the connection, and did not execute independent side-effecting steps beforehand.

If a server-confirmed **queue-time error** occurred, the transaction may be marked errored so a subsequent EXEC returns **EXECABORT**. That differs from a network error yielding no reply at all.

## 5. Timeline: Sending EXEC and Losing the Reply

This is the central scenario:

~~~text
Client                              Redis primary
  |                                    |
  |---- MULTI ------------------------>|
  |<--- OK ----------------------------|
  |---- INCRBY counter 10 ------------>|
  |<--- QUEUED ------------------------|
  |---- LPUSH audit event ------------>|
  |<--- QUEUED ------------------------|
  |---- EXEC ------------------------->|
  |                               Run transaction
  |                               counter incremented by 10
  |                               audit event appended
  |<--- EXEC response -----------------X  Network drops
  |
  X  Client times out, result unknown
~~~

At the instant the client sees a connection error or timeout, **Redis may have executed the entire transaction**, while the reply never made it back to the client.

Another possibility:

~~~text
Client sends EXEC
Network fails before Redis receives the full request
Redis closes connection and drops transaction
Client also experiences a timeout
~~~

**The exact same client-side exception can represent two opposite server outcomes.** You cannot rely solely on messages like "connection reset," "timeout," or "broken pipe" to conclude whether commands committed.

### 5.1. TCP Write Does Not Mean Server Execution

A socket write or driver returning "write accepted" may merely mean bytes entered a local network buffer. It does not prove Redis parsed and ran EXEC.

Conversely, a client write throwing an error does not always prove **zero bytes** of EXEC reached Redis. The boundary between client buffers, TCP stack, network, and Redis parser is where state becomes ambiguous.

### 5.2. The Right Conclusion Must Be UNKNOWN

If the client attempted to send EXEC and did not receive a complete reply, treat **the execution state as UNKNOWN** until proper reconciliation resolves it.

Do not mark it FAILED and resend a non-idempotent transaction. Do not mark it SUCCESS merely because Redis is usually fast.

## 6. Client State Table: Known vs. Unknown

An application needs an explicit state model:

| State | Evidence | Action |
| --- | --- | --- |
| **NOT_SUBMITTED** | Definitely has not sent EXEC | Can prepare initial execution |
| **EXEC_REJECTED** | Redis returned an error aborting before execution | Investigate error before deciding on retry |
| **WATCH_CONFLICT** | EXEC returned nil/null because WATCHed key changed | Re-read data and recompute transaction |
| **EXEC_COMPLETED** | Received complete EXEC reply; inspect every item | Record results; still check per-command errors |
| **EXEC_UNKNOWN** | Attempted EXEC but lost reply/connection | Reconcile; retry only via idempotent mechanism |
| **BUSINESS_COMMITTED** | Durable proof from authoritative system of record | Return business outcome; avoid repeating side effects |

**EXEC_COMPLETED differs from BUSINESS_COMMITTED** when business side effects live outside Redis, or when Redis replication/persistence does not yet meet target durability.

### 6.1. Do Not Infer Outcomes from Exception Classes

A Redis client may throw:

- ConnectionException when the socket closes.
- CommandTimeoutException when awaiting a reply exceeds the deadline.
- CancellationException when an application request is canceled.
- Wrapper exceptions thrown by a connection pool or framework.

These exception classes are **client-side symptoms**, not confirmation records of EXEC's outcome on Redis.

### 6.2. Canceling a Future Does Not Cancel a Server Command

If an HTTP request is canceled after the driver sent EXEC, canceling the Java Future does not guarantee Redis cancels the transaction. The server can still process it and write its reply onto a connection the application already closed or stopped reading.

## 7. Why Retrying the Whole Transaction Can Cause Duplication

Consider a worker updating counters:

~~~redis
MULTI
INCRBY stats:paid-orders 1
LPUSH audit:paid-orders order-1001
EXEC
~~~

Suppose:

1. The first send succeeds, yet the client misses the reply.
2. The client reconnects and runs the same transaction again.
3. The counter increases by **two** and the audit list contains **two** `order-1001` entries.

Redis faithfully executed both transactions the client sent. The bug lies in the **retry policy**, not Redis inconsistency.

### 7.1. Which Commands Are Generally Safer to Retry?

| Command/Operation | If Repeated with Identical Arguments | Notes |
| --- | --- | --- |
| **GET / HGET / ZSCORE** | Writes no data | Usually safe to retry reads, though value may have changed |
| **SET fixed key to fixed value** | Final value is usually the same | TTL/version/side effects must still be evaluated |
| **HSET fixed field to fixed value** | Final value is usually the same | Does not prove a multi-step workflow is idempotent |
| **SADD fixed member** | Does not add duplicate members | Can be a state-idempotent operation |
| **ZADD same member and score** | Similar final state | Check NX/XX/GT/LT flags and external logic |
| **DEL same key** | Repeated deletes yield same absence | Return value/lifecycle effects may differ |
| **INCR / INCRBY / DECRBY** | Mutates again every time | **Never blindly retry** |
| **LPUSH / RPUSH** | Appends duplicate entries | **Never blindly retry** |
| **XADD key * ...** | Generates new entry ID on repeat | **Never blindly retry** |
| **Payment/order calling external API** | Can trigger duplicate external effects | Requires end-to-end idempotency |

Even repeating **SET key value EX 60** can **extend the TTL**, which is not identical to a single write over time. "Command yields the same final value" and "workflow is safe to retry" are not always equivalent.

## 8. WATCH State and Transaction Preconditions

**WATCH** provides optimistic concurrency control:

~~~redis
WATCH key [key ...]
MULTI
...
EXEC
~~~

If a watched key is modified between WATCH and EXEC per Redis rules, EXEC **aborts** and returns the corresponding result, usually represented as nil/null by clients.

Example:

~~~text
Client A: WATCH lab:stock:sku-1
Client A: GET lab:stock:sku-1  -> 10
Client B: DECR lab:stock:sku-1 -> 9
Client A: MULTI
Client A: SET lab:stock:sku-1 9
Client A: EXEC -> nil (aborted due to WATCH conflict)
~~~

This example assumes a dedicated connection per client. Client A must **re-read and recompute** from the new state rather than unconditionally resending the stale computed 9.

### 8.1. WATCH Also Depends on the Connection

WATCH, MULTI, and EXEC are all bound to **the same connection**. If the connection drops before EXEC, WATCH/MULTI state on the old connection cannot be "resumed" on a new connection.

On a new connection, the application must establish WATCH, re-read data, and build a new transaction. Never carry over pre-disconnect reads assuming the old WATCH precondition still holds.

### 8.2. WATCH Does Not Resolve EXEC_UNKNOWN

If the client sent EXEC and lost the reply, any of these may have happened:

- EXEC aborted due to a WATCH conflict.
- EXEC executed successfully.
- EXEC never reached the server.

Without a reply, the client does not know which occurred. **WATCH reduces lost updates when replies are observed**, yet does not turn a post-EXEC timeout into proof of transaction abort.

### 8.3. Key Expiration and WATCH

Redis treats changes to watched keys as signals that can abort a transaction; changes from expiration/eviction must also be considered per Redis semantics and version (from Redis 6.0.9 onward, expiration can abort WATCH). Do not reason about WATCH solely in terms of explicit `SET` commands sent by your application.

## 9. Errors at QUEUED Time vs. Errors During EXEC Execution

There are two very different error classes:

### 9.1. Queue-Time Errors

Example of a command with invalid syntax or arity inside a transaction:

~~~redis
MULTI
SET lab:tx:ok value
INCRBY lab:tx:counter
EXEC
~~~

Here **INCRBY** is missing its increment argument; the server can return an error immediately while queuing. Redis flags the transaction as unexecutable, and EXEC returns **EXECABORT** per standard semantics.

**This is not equivalent to a timeout.** The application receives a definite error reply from Redis and should not suspect partial writes due to a queue-time error.

### 9.2. Runtime Errors Inside EXEC

Suppose `counter` is a String while `bad` is a List:

~~~redis
SET lab:tx:counter 0
LPUSH lab:tx:bad item
MULTI
INCR lab:tx:counter
INCR lab:tx:bad
INCR lab:tx:counter
EXEC
~~~

Both `INCR`s on `counter` can succeed, while `INCR` on the List fails with `WRONGTYPE` in the middle.

The `EXEC` reply is **an array of per-command results**, containing the error element. Redis **does not automatically roll back** the two successful `INCR`s because another command failed.

### 9.3. A Lost Reply Can Also Hide a Runtime Error

If the connection drops after EXEC, the client may not know that one command inside the transaction failed. Thus, a marker saying "sent" or "saw EXEC start" does not prove **all business side effects succeeded**.

**Inspect every element of the EXEC reply** when received; when unreceived, reconcile post-state and data invariants.

## 10. Simulated Money Scenario: Transferring Points Between Two Accounts

Suppose two reward-point accounts:

~~~text
wallet:A = 100
wallet:B = 50

Transfer 10 points from A to B.
~~~

An example strictly for learning MULTI/EXEC:

~~~redis
MULTI
DECRBY wallet:A 10
INCRBY wallet:B 10
EXEC
~~~

If run once validly, expected state:

~~~text
wallet:A = 90
wallet:B = 60
~~~

Yet if EXEC ran, the reply was lost, and the client **re-sent it**, the state becomes:

~~~text
wallet:A = 80
wallet:B = 70
~~~

Total points across both accounts still balance, yet the user transferred **20 instead of 10**.

**This is not a production e-wallet design.** The example omits non-negative balance checks, concurrency conditions, idempotency, auditing, and cross-database transactions. Monetary or regulated point accounts require an authoritative transactional store and reconciliation.

### 10.1. Just Calling GET After a Timeout Is Not Enough

If after a timeout the application reads `A=90` and `B=60`, that **may** suggest the transaction ran, unless concurrent tasks also mutate those keys. Final state does not always uniquely identify which transaction happened.

For instance, another command transferring 10 points back could mask the first transfer's effect. Simply comparing a counter value or two balances is rarely strong proof of **this specific request's** outcome.

### 10.2. A Dedicated Operation Identifier Is Needed

A business operation requires a stable ID like **transferId=tx-1001**. Every retry must reuse **the same transferId**. A durable trail or atomic per-transferId check is needed to avoid processing twice.

## 11. Reconcilable Request-State Model

For request ID **op-1001**, an application can model:

~~~text
CREATED
   |
   v
SUBMITTING
   |
   +----> CONFIRMED_SUCCESS
   |
   +----> CONFIRMED_REJECTED
   |
   +----> UNKNOWN
              |
              v
          RECONCILING
              |
              +--> CONFIRMED_SUCCESS
              +--> CONFIRMED_REJECTED
              +--> NEEDS_MANUAL_REVIEW
~~~

**UNKNOWN is a valid business state**, not a programming bug to disguise by returning "failed." Allow APIs/workers to persist it and re-verify.

### 11.1. Three Forms of Evidence

1. **Complete EXEC reply**: proves the server processed the transaction on that connection and reveals each command's result.
2. **Operation-ID processing trail**: proves the specific request was recorded, provided the marker was written atomically/idempotently with the side effect.
3. **Ledger or record in a source database**: usually more reliable when cross-system precision is needed.

A marker written separately **after** EXEC is unreliable if the client can crash between EXEC and writing the marker. A marker written **before** the side effect also fails to prove the side effect completed.

### 11.2. A Single Check Cannot Eliminate Races

Suppose a client times out, runs `GET marker`, and finds nothing. The first EXEC might still be queued or its reply delayed; resending a non-idempotent transaction can let both run.

Therefore **"GET marker then retry if missing"** is unsafe unless marker creation and the side effect are bound by an atomic/idempotent constraint.

## 12. Designing Idempotency: One Operation ID, One Effect

**Idempotency** in this context means submitting **the same business request** multiple times must not apply multiple side effects beyond the initial success.

Minimum contract:

- Every request carries a unique **operationId** within a defined scope.
- Retries preserve **the exact operationId and business parameters**.
- An already-processed operationId returns **a consistent result** without reapplying effects.
- Same operationId with a different payload must be rejected or flagged as a conflict.
- Markers/dedup records outlive the retry window and regulatory retention needs.
- Lost replies are resolved by **retrying into an idempotent handler**, not re-running raw commands.

### 12.1. Idempotent State Assignment

If the operation is:

~~~redis
SET profile:1001:status active
~~~

resending the same `SET` typically produces the same final value. Even so, timestamps/TTLs, event subscribers, or downstream workflows can keep this from being a fully idempotent business transaction.

### 12.2. Idempotent Conditional Creation

For an object created at most once:

~~~redis
SET order:1001:created 1 NX
~~~

If creation repeats on the same key, Redis can reject the second attempt. This is a simple state technique, yet **setting an NX marker alone is insufficient** if independent counter or database writes happen separately.

### 12.3. Using Operation ID as a Dedup Key

~~~text
dedup:{account42}:op-1001
counter:{account42}:total
~~~

Hash tag **{account42}** puts both keys in the same slot if multi-key scripts/transactions in Redis Cluster must operate on them together. Still, hash tags **do not automatically enforce tenant authorization** and can create hot shards if one account/group carries heavy load.

## 13. Lua Example for Idempotent Execution on Redis

A script can **check a marker and update a counter** in a single execution turn, so retries carrying the same operation ID do not increment the counter a second time under normal conditions.

Example strictly for **test statistics counters**, not monetary transactions:

~~~lua
-- KEYS[1]: dedup:{demo}:op-1001
-- KEYS[2]: counter:{demo}:total
-- ARGV[1]: integer increment
-- ARGV[2]: marker TTL in seconds

local oldResult = redis.call('GET', KEYS[1])
if oldResult then
    return oldResult
end

-- Check type to reduce runtime errors mid-write.
local counterType = redis.call('TYPE', KEYS[2]).ok
if counterType ~= 'none' and counterType ~= 'string' then
    return redis.error_reply('counter key has wrong type')
end

local nextValue = redis.call('INCRBY', KEYS[2], ARGV[1])
redis.call('SET', KEYS[1], tostring(nextValue), 'EX', ARGV[2])
return tostring(nextValue)
~~~

To run from Redis CLI, put the script inside a single `EVAL` command with **2** keys. No separate script file is needed for this lesson. In Java, use your client's Redis scripting API or an appropriate Redis Function.

**Understand this example's limits clearly:**

1. Lua lets the server execute commands consecutively **without other clients interleaving**; retries with a live marker return the prior result.
2. **Lua has no rollback**: if `INCRBY` succeeds yet `SET marker` hits a runtime error (e.g., OOM or config error), the counter side effect may persist without the marker saved. Production code must prevent/test all possible errors and design operations/sources of truth to avoid partial states.
3. If Redis failover loses an acknowledged update due to async replication/persistence, markers and counters may not match what the client observed. Never treat scripts as durable exactly-once.
4. **Marker TTL** must exceed late-retry horizons; retrying after TTL expiry can increment again.
5. **INCRBY** can fail on invalid values, non-integers, or signed 64-bit overflow; validate beforehand and define error handling.
6. In Redis Cluster, **both KEYS must share the same hash slot**; never reference undeclared keys inside the script.

The script demonstrates **server-side atomic check-and-write**, not an all-scenario durable ledger design.

## 14. Redis WATCH + MULTI Still Needs an Operation ID

An optimistic locking pattern can check a marker before writing:

~~~redis
WATCH dedup:{demo}:op-1001 counter:{demo}:total
GET dedup:{demo}:op-1001
MULTI
INCRBY counter:{demo}:total 1
SET dedup:{demo}:op-1001 done
EXEC
~~~

In real applications:

1. WATCH all keys participating in the condition.
2. GET the marker **before MULTI**.
3. If the marker exists, UNWATCH and return the recorded result.
4. If absent, build the transaction with INCRBY and SET marker.
5. Call EXEC and inspect replies; on WATCH conflict, re-read and retry per policy.
6. On `EXEC_UNKNOWN`, **never retry a plain INCRBY transaction**; restart the WATCH/marker-check flow on a fresh connection.

**Limitations:** WATCH protects optimistic concurrency on a live primary, yet does not automatically solve failover, lost replies, or runtime errors inside EXEC. If a wrong-type counter or OOM errors one command, the transaction can still apply partial writes as noted earlier.

### 14.1. Do Not Misuse Connection Pools

WATCH, MULTI, and EXEC must stay on **the same physical connection**. If Java grabs connection A for WATCH, connection B for GET/MULTI, and connection C for EXEC, concurrency control breaks.

In Spring Data Redis, use **SessionCallback** or equivalent connection-binding callbacks rather than calling disconnected template methods and assuming the pool pins the connection across requests.

## 15. When Database Transactions and Transactional Outboxes Are Needed

For payments, orders, financial limits, or critical reward points, a safer architecture uses an **authoritative database** with a unique constraint on operation ID:

~~~sql
CREATE TABLE processed_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    payload_hash VARCHAR(128) NOT NULL,
    result_code  VARCHAR(50),
    created_at   TIMESTAMP NOT NULL
);
~~~

One database transaction can:

1. Insert the operation ID (unique).
2. Verify `payload_hash` to reject ID reuse with different content.
3. Apply the transfer/business state update.
4. Write the result and event to an outbox table in the same database transaction.
5. Commit; retries with the same ID return the stored outcome.

An outbox publisher updates the Redis cache/Stream using retries and deduplication. When Redis encounters `EXEC_UNKNOWN`, the database still holds the authoritative record of the primary business effect, giving reconciliation a solid foundation.

### 15.1. Do Not Call This a Cross-Redis-and-SQL Transaction

MULTI/EXEC does not create an atomic transaction across Redis and PostgreSQL/MySQL. Either of these workflows can happen:

~~~text
Redis EXEC success
Database COMMIT fails
~~~

or:

~~~text
Database COMMIT success
Redis EXEC reply lost
~~~

You need **outboxes, sagas, reconciliation, or idempotent consumers** depending on requirements—never label MULTI/EXEC a distributed transaction.

## 16. Java/Lettuce: Distinguishing EXEC Outcomes and Network Errors

Java 17+ example using Lettuce with local standalone Redis. This illustrates **`EXEC_UNKNOWN`**, not production e-wallet code.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class TransactionExample {

    public void incrementForDemo() {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        boolean execAttempted = false;

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();
            commands.multi();
            commands.incrby("lab:tx:counter", 1);

            // Mark right before calling EXEC: errors after this point
            // must not be assumed to mean the transaction did not run.
            execAttempted = true;
            TransactionResult result = commands.exec();
            System.out.println("EXEC result: " + result);

            // Real apps must check transaction discarded state
            // and every error element inside the EXEC reply.
        } catch (RedisConnectionException |
                 RedisCommandTimeoutException ex) {
            if (execAttempted) {
                System.err.println(
                    "EXEC_UNKNOWN: reconcile; do not blindly retry INCRBY"
                );
            } else {
                System.err.println(
                    "Disconnected before application called EXEC"
                );
            }
            // Do not blindly re-invoke incrementForDemo().
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Important points:**

- Redis clients may auto-buffer/reconnect or have their own retry settings. The **`execAttempted` flag** illustrates application-layer intent, **not absolute protocol proof**.
- If `execAttempted` is true and a timeout/connection loss happens, treat the outcome as **UNKNOWN**.
- Inside MULTI, a `QUEUED` reply must never be treated as the new `INCRBY` value.
- When `EXEC` returns a result list, inspect **every element**; a runtime error is not automatically rolled back.
- Never share the same transaction connection across independent threads unless the driver guarantees your desired isolation semantics.
- The localhost URI is for lab use only; production needs auth, TLS, timeouts, pooling, and appropriate Redis Cluster config.

### 16.1. Spring Data Redis and SessionCallback

With **`RedisTemplate`/`StringRedisTemplate`**, Redis transactions must keep commands on the same connection. **`SessionCallback`** is one mechanism to group MULTI, operations, and EXEC inside one session.

If code simply runs:

~~~java
redisTemplate.multi();
redisTemplate.opsForValue().increment("lab:tx:counter");
redisTemplate.exec();
~~~

as disconnected calls without proper connection binding, behavior depends on Spring Data Redis transaction support/connection configuration; do not assume they share a single connection.

**Do not retry a Spring transaction callback containing INCRBY if it already reached EXEC and lost the reply.** Build a service layer with operation IDs/idempotency and UNKNOWN state rather than a blanket retry interceptor on every `RedisException`.

### 16.2. Command Timeouts and HTTP Deadlines

Suppose an HTTP gateway sets a 1-second timeout while the Redis client timeout is 2 seconds, and the request is canceled at 1 second. Redis may still process the transaction after the HTTP client has closed its connection.

A sound design needs:

- Clear deadlines propagated from HTTP down to Redis and databases.
- Pending/unknown status lookup by operation ID.
- Never re-sending non-idempotent operations just because the HTTP client retried.
- Logging correlation ID, transaction ID, and EXEC dispatch stage.
- Metrics tracking timeout rates and reconciliation outcomes.

## 17. Automatic Retry, Reconnect, and Command Replay

Many Redis libraries offer **auto-reconnect**, offline command queuing, or automatic retries under certain conditions. While helpful for simple GET/SET, these features can cause surprises with MULTI/EXEC.

### 17.1. Never Assume Reconnect Preserves a Transaction

Transaction state lives on the old Redis connection. After reconnecting, a fresh connection does not automatically inherit the prior MULTI queue or WATCH state. If the driver replays partial commands or the application resumes mid-workflow without rebuilding the whole transaction, errors or altered semantics can occur.

Inspect the replay/offline-queue mechanics of **your exact client version** instead of assuming `autoReconnect=true` makes MULTI/EXEC safe.

### 17.2. Stacked Retries Across Layers Multiply Effects

Example:

~~~text
HTTP client retries on timeout
  ->
API service retries on Redis exception
  ->
Redis driver retries on reconnect
~~~

If all three layers repeat a transaction containing INCRBY without sharing an operation ID and proper dedup, side effects can trigger multiple times.

Define **retry policies by operation semantics**, not solely by exception type:

- Retry idempotent reads with bounds and backoff.
- Retry idempotent writes after checking TTL/version and auxiliary side effects.
- For non-idempotent writes, retry only via **idempotent endpoints** that can reconcile.
- Never retry endlessly when Redis/SQL is overloaded.

### 17.3. Connection Pools Must Evict Corrupted State

If a connection is in MULTI and Java throws an exception before EXEC, never return that connection to the pool as clean unless the transaction was DISCARDed or the connection was properly reset.

On a **live** connection, **`DISCARD`** drops QUEUED commands and ends an un-EXECed transaction:

~~~redis
DISCARD
~~~

If the connection is dead, open a fresh one; never try sending DISCARD to "cancel an already-running EXEC" on Redis.

## 18. Redis Cluster and Transaction Hash Slots

Redis Cluster partitions keys by **hash slot**. Multi-key transactions must obey the multi-key/same-slot constraints of your Redis Cluster topology.

Two keys not guaranteed to share a slot:

~~~text
wallet:accountA
wallet:accountB
~~~

When a multi-key transaction in Redis Cluster is needed, design explicit hash tags:

~~~text
wallet:{group42}:accountA
wallet:{group42}:accountB
dedup:{group42}:op-1001
~~~

All keys containing **{group42}** route to the same slot. Note this can create a hot slot if a group receives heavy traffic.

### 18.1. CROSSSLOT Is Not EXEC_UNKNOWN

If a client receives an explicit **CROSSSLOT** error before execution, that is a deterministic routing/key-placement failure. Do not lump it into "Redis may have run it and lost the reply."

However, if the connection drops and yields zero reply after attempting to send EXEC, **never infer from seemingly valid Cluster config that the transaction definitely succeeded**.

### 18.2. Failover Between Transaction and Reply

In Redis Cluster/Sentinel, a primary can fail right around EXEC:

~~~text
Primary A receives EXEC and processes it
A has not replicated enough to replica B
A loses connection / loses role
B becomes primary
Client reconnects to B
~~~

Data on B may lack the final update A processed, depending on replication/persistence. **An atomic command on one primary is not a consensus transaction with absolute durability.**

## 19. WAIT, WAITAOF, and Durability Limits

Certain commands help observe replication/persistence progress after writes:

- **WAIT** waits for a number of replicas to acknowledge receiving prior writes on the connection, per Redis semantics.
- **WAITAOF** on supported versions (e.g., Redis 7.2+) waits for local/replica AOF durability acknowledgments per arguments.

Understand the limits:

1. **WAIT does not turn asynchronous Redis replication into strong consistency** and does not guarantee zero write loss in every failover scenario.
2. WAITAOF and AOF fsync improve persistence per config, **without automatically providing business exactly-once**.
3. If an EXEC reply was lost, the client may not know whether the transaction ran; calling WAIT on a **new connection** does not magically confirm the old connection's effects.
4. Wait commands have timeouts and return semantics to inspect separately; replica acknowledgment counts do not prove external SQL transactions committed.
5. Do not stick WAIT/WAITAOF inside MULTI arbitrarily expecting identical waiting semantics as when called outside per documentation.

**Data durability** and **determining the outcome of one request submission** are two related yet distinct problems.

## 20. Fault Injection to Test EXEC_UNKNOWN

You do not need a production outage to test this behavior. In a lab environment, use a network proxy, chaos testing, or a test client that intentionally closes connections at defined points.

### 20.1. Three Cut Points

~~~mermaid
flowchart TD
    A["MULTI"] --> B["QUEUED commands"]
    B --> C{"Cut point?"}
    C -->|Before sending EXEC| D["Known: queued commands did not execute"]
    C -->|While sending EXEC| E["UNKNOWN"]
    C -->|After Redis runs EXEC, before reply received| F["UNKNOWN from client perspective"]
    E --> G["Reconcile / idempotent retry"]
    F --> G
~~~

Test scenarios:

| Case | Fault Injection | What to Verify |
| --- | --- | --- |
| **C1** | Close connection after QUEUED, definitely before EXEC | Counter does not increment from that transaction |
| **C2** | Drop connection right while sending EXEC | Client records UNKNOWN; no blind retry |
| **C3** | Proxy drops EXEC reply after server processed it | Counter increments once; app records UNKNOWN and reconciles |
| **C4** | WATCH conflict reply arrives | EXEC aborts; app re-reads and recomputes |
| **C5** | Runtime WRONGTYPE inside EXEC | Do not assume all commands rolled back |
| **C6** | Replica failover around EXEC | Run reconciliation against source of truth |
| **C7** | HTTP timeout then client retries same operationId | No duplicate side effects if handler is idempotent |
| **C8** | Retry after dedup marker TTL expires | Check duplication risk from too-short dedup window |

**Never provoke failovers or drop production networks for demonstrations.** Run tests in an isolated staging environment with synthetic data and reset capability.

### 20.2. Proper Assertions Go Beyond "Got a Response"

A test should verify:

- Counter or balance after each case.
- Number of times the operation ID was recorded.
- Number of events emitted for the same business ID.
- API status returning SUCCESS/FAILED/UNKNOWN matching evidence.
- Retrying with the same operation ID returns a consistent outcome.
- No broken transaction connections are returned to the pool.
- Operational metrics/records reflect unreconciled unknowns.

## 21. Runbook When an Application Hits Timeouts Around EXEC

When production returns network errors after attempting EXEC, follow this procedure:

### Step 1 — Scope the Incident

Record:

- Operation ID and task type.
- Keys/commands included in the transaction.
- Stage reached: MULTI sent, commands queued, or EXEC sent.
- Network/timeout error and Redis node/slot involved.
- Client version, retry config, pooling, reconnect settings.
- Whether WATCH was used.
- Whether the connection was closed/reset.

Do not log secrets, tokens, or unnecessary sensitive payloads.

### Step 2 — Classify the Outcome

- If **EXEC was definitely not sent** → NOT_SUBMITTED.
- If **explicit EXECABORT or WATCH nil received** → transaction aborted per respective semantics.
- If **complete EXEC received** → inspect each command result.
- If **attempted EXEC but lost reply** → EXEC_UNKNOWN.

### Step 3 — Halt Non-Idempotent Retries

Disable or cap automatic retries for workflows containing `INCRBY`/`LPUSH`/`XADD` and non-idempotent side effects. Never "fix" by adding a sleep and retrying without deduplication or reconciliation.

### Step 4 — Reconcile by Operation ID

Prefer checking atomically bound markers/records or the authoritative database. If only an aggregate counter exists, proceed carefully because concurrent tasks can obscure whether your specific request ran.

### Step 5 — Recover Under Control

- If already committed: return the prior outcome without re-executing.
- If confirmed uncommitted: resubmit only through an idempotent handler.
- If still indeterminate: keep UNKNOWN/NEEDS_REVIEW; never guess.
- If partial runtime error occurred: run business-level reconciliation/compensation.

### Step 6 — Prevent Recurrence

Add operationId/idempotency, align timeouts, fix connection binding, add fault-injection tests, alerting, and rollback/compensation workflows. Consider moving critical sources of truth into database transactions/outboxes.

## 22. Metrics, Logging, and Connection Observability

Useful metrics:

| Metric | Meaning |
| --- | --- |
| **redis_exec_attempt_total** | Number of times the app attempted to send EXEC |
| **redis_exec_completed_total** | Complete EXEC replies received |
| **redis_exec_unknown_total** | Submissions lacking a definite outcome |
| **redis_exec_watch_abort_total** | WATCH conflicts with confirmed abort reply |
| **redis_transaction_runtime_error_total** | EXEC replies containing command errors |
| **redis_reconciliation_pending** | Operations awaiting reconciliation |
| **redis_reconciliation_age_seconds** | Age of oldest UNKNOWN request |
| **idempotency_duplicate_suppressed_total** | Duplicate retries blocked |
| **redis_connection_reset_total** | Connection reset frequency |
| **redis_failover_events_total** | Primary role-change events |

These are **suggested application-side metric names**, not built-in Redis metrics.

Redis commands for infrastructure observability:

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO replication
redis-cli INFO persistence
redis-cli SLOWLOG GET 10
~~~

**SLOWLOG is not a complete transaction history log**, and an EXEC missing from SLOWLOG does not prove it never ran. Never run MONITOR long-term in production just to trace a single request ID due to overhead and data-exposure risks.

Log in Java with correlationId/operationId and command-send stage; remember **"sending EXEC" in a log does not prove Redis processed EXEC**.

## 23. Redis CLI Practice Labs

All exercises use local/staging instances only and the prefix **lab:tx:**. Never test with real money, production orders, or customer-facing Redis primaries.

### Exercise 1 — Proving QUEUED Has Not Written

Open two `redis-cli` terminals connected to the same Redis instance.

Terminal A:

~~~redis
MULTI
INCRBY lab:tx:counter 10
~~~

Terminal B:

~~~redis
GET lab:tx:counter
~~~

Know the initial value beforehand. Observe Terminal B does not yet see the +10 increment. Terminal A runs:

~~~redis
DISCARD
~~~

Check again: the QUEUED `INCRBY` never executed.

### Exercise 2 — EXEC Returning Multiple Results

~~~redis
MULTI
INCRBY lab:tx:orders 1
INCRBY lab:tx:events 1
EXEC
~~~

Note the two values returned in the reply. Explain why `QUEUED` was not the real count.

### Exercise 3 — WATCH Conflict

Client A:

~~~redis
WATCH lab:tx:stock
GET lab:tx:stock
~~~

Client B mutates the key using an `INCR`/`SET` matching the key type. Client A proceeds with MULTI, SET value, EXEC. Inspect the WATCH abort result and rewrite the read/compute flow on a fresh connection.

### Exercise 4 — Runtime Errors Do Not Roll Back

On test Redis, create one String and one List:

~~~redis
SET lab:tx:good 0
LPUSH lab:tx:bad item
MULTI
INCR lab:tx:good
INCR lab:tx:bad
INCR lab:tx:good
EXEC
~~~

Inspect **lab:tx:good**. Why didn't a wrong-type command in the middle undo the other commands?

### Exercise 5 — Simulating Disconnect Before EXEC

In a controlled test client, after receiving `QUEUED`, close the connection **without sending EXEC**. Reconnect and read the counter. Explain why queued commands were dropped when the old connection closed.

### Exercise 6 — Lost Reply After EXEC

Use a test proxy able to drop server replies after EXEC is processed. Send a counter-incrementing transaction and drop the reply. Check:

1. Which exception does the Java client receive?
2. Did the counter increment?
3. If `INCRBY` is resent, what happens?
4. Should application state be SUCCESS, FAILED, or UNKNOWN before reconciliation?

### Exercise 7 — Idempotency with Operation ID

Design an endpoint accepting:

~~~json
{
  "operationId": "op-1001",
  "counterKey": "counter:{demo}:total",
  "increment": 1
}
~~~

Send the exact same payload twice, injecting a fault after the first call. The goal is for the counter to increase **once** per operationId. Specify the marker, dedup retention, script runtime error risks, and authoritative store for critical business data.

### Exercise 8 — HTTP Retries and Redis Driver Retries

An HTTP client sends a request and times out. The API retries twice; the Redis driver also has auto-reconnect enabled. Draw a timeline marking cases where a single operation can execute multiple times without idempotency.

### Exercise 9 — Redis Cluster

Suppose MULTI touches **wallet:A** and **wallet:B** in Cluster. Explain the `CROSSSLOT` possibility, design keys with a shared hash tag, and state the hot-slot risk of forcing every account into one slot.

### Exercise 10 — Choosing a Source of Truth

Design a reward-points system using a relational database and Redis cache. Write the processing flow using unique operation IDs, database transactions, outbox, idempotent Redis updates, reconciliation, and an UNKNOWN metric. Explain why MULTI/EXEC alone cannot guarantee a point credit applies only once across both Redis and the database.

## 24. Self-Assessment Questions

1. At what moment does Redis execute QUEUED commands?
2. Why does receiving QUEUED not mean a counter has incremented?
3. If a client definitely has not sent EXEC, what happens to queued commands when the connection closes?
4. If EXEC was sent and timed out, why can't you assume the transaction failed?
5. Does completing a TCP socket write prove Redis executed EXEC?
6. How does a complete EXEC reply differ from durable state in a database or replica?
7. Does Redis MULTI/EXEC roll back all commands if one command raises WRONGTYPE at runtime?
8. How do queue-time errors and runtime errors in EXEC differ?
9. When WATCH conflicts and EXEC returns nil, is that an unknown outcome or a confirmed abort?
10. Does WATCH automatically persist across a new connection after reconnect?
11. Why doesn't WATCH eliminate uncertainty when an EXEC reply is lost?
12. What consequences can repeating `INCRBY`, `LPUSH`, or `XADD *` cause?
13. Is repeating `SET` with a fixed value always completely idempotent regarding TTL and workflows?
14. Why isn't reading a counter after a timeout always enough to prove which request incremented it?
15. How must an operation ID be handled across retries?
16. Why does checking `GET marker` separately and retrying if missing still have a race condition?
17. Does a Lua script roll back previously succeeded commands if a later command errors?
18. How does an expiring dedup marker TTL affect a very late retry?
19. When are database unique constraints and transactional outboxes required?
20. Why must Spring Data Redis keep the same connection for WATCH/MULTI/EXEC?
21. What constraints does Redis Cluster impose on multi-key transactions?
22. Do `WAIT`/`WAITAOF` completely solve `EXEC_UNKNOWN`?
23. Why doesn't canceling an HTTP request or Java Future guarantee canceling EXEC on the server?
24. What status should the runbook return when there is no proof whether a transaction succeeded or failed?
25. Should fault-injection tests verify only HTTP responses, or also data state and operation IDs?

**Points to remember:** Redis **MULTI/EXEC** executes QUEUED commands transactionally, yet **disconnecting after attempting to send EXEC yields an indeterminate outcome** if the client receives no reply. **A timeout is not a rollback, and a retry is not harmless.** Clearly distinguish **EXEC not sent**, **EXEC aborted with reply**, **EXEC completed with reply**, and **EXEC_UNKNOWN**; apply **operation-ID idempotency, reconciliation, durable data sources, and fault injection** to prevent duplicated side effects. With Java, Redis Cluster, or multi-step workflows, protecting connections, hash slots, replication, and persistence is just as critical as the transaction itself.
