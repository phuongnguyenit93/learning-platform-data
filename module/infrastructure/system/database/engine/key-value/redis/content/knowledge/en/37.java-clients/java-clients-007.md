# Pipelines, Transactions, and Lua Execution from Java

Pipelines, transactions, and Lua can all make a multi-command Redis operation cleaner on the Java side, but they solve different problems. Pipelines reduce how many times the application must wait on the network. Transactions group a set of commands to execute without commands from other clients interleaving in between. Lua brings read, check, and update logic to Redis to execute in one call atomically with respect to other clients.

Choosing the right tool requires distinguishing performance, atomicity, race conditions, and how to handle unknown outcomes after timeouts. This lesson uses Jedis and Lettuce for illustration, while specifying Redis Cluster limits and the boundary between Redis and external systems.

## 1. Comparing Before Writing Code

| Property | Pipeline | MULTI/EXEC | Lua |
|---|---|---|---|
| Primary goal | Reduce wait time across multiple commands | Execute a group of commands without interleaving | Run Redis-side logic based on read data |
| Can other clients interleave commands between steps? | Yes | Not during EXEC execution | Not while the script executes |
| Use prior step's result to decide the next step | Not within the same pre-sent batch | Not with Java logic inside the queued section | Yes, via logic inside the script |
| Check contention before writing | Must design separately | Can use WATCH | Read and check inside the script |
| Roll back already-executed writes on runtime error | No | No | No general rollback |
| Reduce network round trips | Yes | Depends on how the client sends and workflow | Usually a single call for logic in the script |
| Touch systems outside Redis in the same transaction | No | No | No |

An operation can combine techniques. For instance, a client can pipeline sending transaction commands to cut network overhead. However, optimizing command dispatch does not change transaction semantics.

Before picking among these three techniques, check whether Redis already has a fitting single command. `INCR`, `HINCRBY`, `SET` with expiration, or an appropriate data-structure command is often clearer than assembling a multi-step workflow yourself.

## 2. Pipelines Reduce Network Wait Overhead

If Java sends one command, waits for the response, and only then sends the next command, total time for many commands includes multiple round-trip waits.

Idealized estimate for `n` commands:

```text
Sequential: n × RTT + total execution time
Pipeline:   roughly one wait for the batch + total execution time
```

In practice there is also payload transmission, buffering, decoding, scheduling, and server load. Pipelining does not make commands run in parallel on a single Redis node according to batch count.

For example, a batch of 100 commands with a 2 ms RTT and roughly 20 microseconds per command execution can incur around 200 ms of network waiting if sent sequentially. Batching can significantly reduce that waiting portion. This is an explanatory model, not a benchmark for every environment.

### 2.1. Pipelining with Jedis

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public void loadProductSummary(JedisPool pool) {
    try (Jedis jedis = pool.getResource();
         Pipeline pipeline = jedis.pipelined()) {

        Response<String> name = pipeline.get("cache:{product:815}:name");
        Response<Long> views = pipeline.incr("stat:{product:815}:views");
        Response<Long> ttl = pipeline.ttl("cache:{product:815}:name");

        pipeline.sync();

        String productName = name.get();
        long currentViews = views.get();
        long remainingSeconds = ttl.get();
        useSummary(productName, currentViews, remainingSeconds);
    }
}
```

`useSummary` represents application logic. The `Response` holders are read after syncing the batch. Do not use their values to construct a subsequent command before the batch has actually been sent and read back.

The connection is borrowed for the entire pipeline scope. Do not return it to the pool and then call `sync()` or read results in another task.

Each command still has its own result. One command hitting `WRONGTYPE` does not mean other commands did not run. Handle errors per the client's contract: a data error in one response differs from an I/O error that leaves multiple commands' outcomes unclear.

### 2.2. Sending Multiple Async Commands with Lettuce

With Lettuce, commands can be sent before waiting for all results:

```java
var async = connection.async();
var name = async.get("cache:{product:815}:name");
var views = async.incr("stat:{product:815}:views");

CompletableFuture.allOf(
        name.toCompletableFuture(),
        views.toCompletableFuture()
).join();

String productName = name.toCompletableFuture().join();
Long currentViews = views.toCompletableFuture().join();
```

This example requires `java.util.concurrent.CompletableFuture` and an already-created Lettuce connection. Commands are dispatched without waiting for each individual result, while flushing and I/O batching depend on client configuration. Do not infer each future is a separate packet or a separate connection.

Lettuce offers manual flush control for batching sends. If used, allocate a dedicated connection for the batch and an explicit flush flow. Do not disable auto-flush on a connection shared by other requests; their commands could sit stuck in the buffer too. With the synchronous API, waiting for a result before flushing can make the application wait on an unsent command.

## 3. Pipelines Do Not Replace Atomicity

Suppose a purchase operation does:

```text
GET stock:{sku:815}
If in stock then DECR stock:{sku:815}
```

A pipeline does not let Java read the `GET` result and conditionally alter a command already pre-sent in the same batch. Even if split into two batches, another client can modify stock between the read and the write.

Similarly, pipelining two commands:

```redis
SET session:abc value
EXPIRE session:abc 900
```

is not a guarantee against intermediate state or a failure between the two changes. When suitable, using a single `SET` with expiration expresses intent better.

Pipelining suits many independent operations or sequences that do not need intermediate results to branch. Read–check–write requirements need WATCH, Lua, or a Redis command that already encapsulates that condition.

### 3.1. Bounding Batch Size

Large batches hold many commands and results in memory on both the Java and Redis sides. A huge pipeline can raise tail latency and force other workloads to contend for network or processing time.

Bound by both command count and total bytes. Measure batch duration, memory, response size, and impact on small requests. Do not choose batch sizes based solely on a test with tiny payloads.

If the connection drops mid-batch, some commands may have already executed. Do not retry an entire batch containing `INCR`, `LPUSH`, or other side effects without an appropriate deduplication policy.

## 4. `MULTI`/`EXEC` Executes a Pre-Known Set of Commands

Redis transactions use:

```text
MULTI
queued commands
EXEC
```

Commands execute during `EXEC` without commands from other clients interleaving between them. However, a Redis transaction is not a database transaction with general rollback, nor does it let Java branch based on the result of each command while queuing.

Example updating cart metadata along with expiration:

```java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Response;
import redis.clients.jedis.Transaction;

public void openCart(JedisPool pool) {
    String key = "cart:{user:42}";
    try (Jedis jedis = pool.getResource()) {
        Transaction transaction = jedis.multi();
        Response<Long> fieldsAdded = transaction.hset(
                key, Map.of("status", "OPEN", "currency", "VND"));
        Response<Long> expirySet = transaction.expire(key, 900);

        List<Object> results = transaction.exec();
        if (results == null) {
            throw new IllegalStateException("Transaction was not executed");
        }

        long added = fieldsAdded.get();
        long expiryResult = expirySet.get();
        checkCartResults(added, expiryResult);
    }
}
```

`checkCartResults` is application logic verifying results. A Hash of the right type is a precondition of the example. If the key already holds a different data type, `HSET` may fail while `EXPIRE` can still execute. Thus receiving an `EXEC` response does not itself prove every command succeeded.

Do not read `fieldsAdded.get()` before `EXEC` to decide whether to queue `EXPIRE`. At that point the transaction has not executed the commands yet.

## 5. Two Transaction Error Groups to Distinguish

### 5.1. Errors While Queuing

An invalid command during queuing, such as wrong argument count, can cause the transaction not to execute at `EXEC`. The client must report the error and clean up state properly.

### 5.2. Errors During Execution

A syntactically valid command with the wrong data type can error when `EXEC` runs. Other commands in the transaction can still run. Redis does not automatically restore state to before the transaction.

Semantic example:

```redis
SET demo:wrongtype text
MULTI
HSET demo:wrongtype field value
SET demo:other completed
EXEC
```

`HSET` hits a type error; `SET demo:other` can still succeed. This is why you must check data types, permissions, input conditions, and each individual result instead of using one generic catch block and assuming everything rolled back.

With Jedis, distinguish `null` caused by a WATCH-aborted transaction from an error in a command's result and connection errors. How the library surfaces exceptions depends on the API, so error-handling paths must be verified on your chosen version.

## 6. `WATCH` for Contention-Checked Updates

`WATCH` detects whether a key changed after the read step but before `EXEC`. If the condition is violated, `EXEC` does not execute the queued commands and returns the corresponding abort result.

Workflow:

```text
WATCH stockKey
GET stockKey
check quantity in Java
MULTI
SET stockKey new quantity
EXEC
```

If there is contention, re-read and retry within bounds. Do not reuse the old read result to attempt writing again.

The Java pseudocode below illustrates one attempt. It assumes the inventory key stores an integer String with no TTL and the input quantity has already been validated:

```java
jedis.watch(stockKey);
String raw = jedis.get(stockKey);
long currentStock = raw == null ? 0 : Long.parseLong(raw);

if (currentStock < quantity) {
    jedis.unwatch();
    return NOT_ENOUGH_STOCK;
}

Transaction transaction = jedis.multi();
Response<String> written = transaction.set(
        stockKey, Long.toString(currentStock - quantity));
List<Object> results = transaction.exec();

if (results == null) {
    return CONFLICT_RETRY_WITH_FRESH_READ;
}
written.get();
return RESERVED;
```

Uppercase result values are application-layer symbols. `quantity` must be positive and within the allowed data range. The example uses `SET` and assumes the key has no TTL; if TTL is part of business logic, preserve or update it intentionally.

The entire workflow must use the same exclusively owned connection. Do not `WATCH` on connection A, read on B, and `EXEC` on C. Nor allow unrelated requests to inject commands into that connection's transaction state.

### 6.1. Retries and Cleanup

Retries need a maximum attempt count or deadline, optionally adding backoff with jitter under heavy contention. If conflicts keep happening on a hot key, Lua or a different data model may fit better.

When aborting before `MULTI`, call unwatch. When already inside a transaction that has not executed, discard according to the client's protocol and API. If the connection errors or enters an unknown state, use the appropriate resource eviction mechanism rather than returning a dirty connection to the pool.

A successful `EXEC` or a WATCH abort clears the corresponding watch state. Still, mid-workflow exception paths need explicit cleanup; never assume every catch block leaves the connection ready for the next request.

## 7. Lua Moves Decisions to Where the Data Lives

Lua is useful when you need to read a value, check a condition, and update without network round trips between steps. The script executes atomically with respect to other clients: their commands do not interleave between the script's steps.

A common use case is incrementing a counter and setting expiration right when creating the first window:

```text
INCR counter
if result is 1 then set TTL
return count and remaining TTL
```

If sent as two separate commands, the process could crash after `INCR` and before setting TTL. Lua consolidates this logic on the Redis side while also validating arguments before writing.

Example script for a window starting from the first increment:

```lua
local ttlMillis = tonumber(ARGV[1])
if ttlMillis == nil
    or ttlMillis < 1
    or ttlMillis > 86400000
    or ttlMillis ~= math.floor(ttlMillis) then
    return redis.error_reply('INVALID_TTL_MILLIS')
end

local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('PEXPIRE', KEYS[1], string.format('%.0f', ttlMillis))
end

local remainingMillis = redis.call('PTTL', KEYS[1])
return { count, remainingMillis }
```

The one-day max TTL here is an illustrative limit of the script contract. Subsequent increments do not extend the TTL, so this is not a sliding window nor does it align windows to wall-clock minutes automatically.

The script assumes the key is a counter within a valid value range. If the key has the wrong type or does not contain a valid integer for `INCR`, the command errors. If the key pre-existed without a TTL, `count == 1` will not automatically fix that history; the application needs a policy to detect and repair invalid state.

Validating inputs before writing reduces data errors, but does not provide general rollback. If a command errors after a previous write succeeded, the script does not automatically undo prior changes.

## 8. Calling Lua from Java and Decoding Results

Jedis can call `EVAL` with separate key and argument lists:

```java
List<String> keys = List.of("rate:{user:42}:invoice");
List<String> args = List.of("60000");

try (Jedis jedis = pool.getResource()) {
    Object raw = jedis.eval(script, keys, args);
    List<?> values = (List<?>) raw;

    long count = ((Number) values.get(0)).longValue();
    long remainingMillis = ((Number) values.get(1)).longValue();
    applyRatePolicy(count, remainingMillis);
}
```

`script` is the Lua source above, and `applyRatePolicy` is application logic. In production, validate the result shape and map errors explicitly, rather than letting a Lua contract change cause confusing `ClassCastException` errors anywhere.

Lettuce provides an `eval` API with a specified output type, such as `ScriptOutputType.MULTI` for list results. Choose the output type to match the script contract, not arbitrarily based on whatever type the caller wishes for.

A good result contract defines:

- What each position or field means.
- Which values are integers, strings, or lists.
- Whether business errors return a result code or an error reply.
- Time units, value ranges, and contract version.

Do not arbitrarily convert all 64-bit integers into Lua numbers for arithmetic while ignoring precision. Large IDs should be kept as strings when arithmetic is unnecessary. Also verify RESP mappings, codecs, and Java types of your client.

### 8.1. `KEYS` and `ARGV` Are Two Different Input Types

Redis keys accessed by the script must be declared explicitly in the keys list. `ARGV` is for data such as durations, quantities, and operation codes, not a way to hide key names from routing mechanics.

Do not assemble a hidden key name from payload data or read a value and arbitrarily treat it as a new key without designing for script and Cluster rules. Explicit key declarations enable routing, slot checking, and understanding impact scope.

## 9. `EVALSHA` and the Script Cache

`SCRIPT LOAD` loads a script and returns its SHA. Afterward `EVALSHA` sends the SHA instead of resending the entire body. This is a transmission optimization and script reuse mechanism, not a stronger form of transaction than `EVAL`.

With Jedis, a fallback pattern for missing-script errors:

```java
try {
    return jedis.evalsha(sha, keys, args);
} catch (JedisNoScriptException missingScript) {
    return jedis.eval(script, keys, args);
}
```

The example requires importing the corresponding Jedis exception. Fall back only on the specific `NOSCRIPT` error. Do not catch every timeout and re-run `EVAL`, because the previous script may have already executed and an operation like `INCR` would be applied twice.

The script cache is not business data guaranteed to persist forever. Restarts, failovers, administrative operations, or versioned cache management can remove a script from the node that needs to execute it.

In Cluster, the cache is per node. Loading a script on one node does not mean every node has it, and after slot migration the execution target can change. Use topology-aware script mechanisms in your client or perform per-node fallback properly.

If `EVALSHA` is inside a pipeline, a `NOSCRIPT` error on one command does not permit blindly resending the whole pipeline: other commands may have already succeeded. Choose a preloading strategy, use `EVAL` where appropriate, or fall back individually per operation with result tracking.

## 10. Limits on Redis Cluster

Multi-key transactions and multi-key scripts must obey Redis Cluster's same-hash-slot constraint. Hash tags can be used for keys belonging to the same business unit:

```text
stock:{sku:815}
reservation:{sku:815}:order-9001
```

The `{sku:815}` part places both keys in the same slot. A script can coordinate them within permitted bounds.

Do not group all data under an `{all}` tag just so any transaction can run. Doing so concentrates all load onto one slot and loses Cluster's horizontal distribution.

Pipelines differ from transactions here. A Cluster client may support pipelining routed across multiple nodes, though behavior, result ordering, and APIs depend on the library. Do not take a standalone pipeline on one `Jedis` and assume it automatically handles keys across multiple slots.

A multi-node pipeline also does not create global ordering or cross-node atomicity. If business logic genuinely requires updating entities across multiple slots, change the key model or design a distributed workflow with recovery and reconciliation.

## 11. Timeouts and Unknown Outcomes

Three outcomes must be distinguished:

```text
Known succeeded
Known not executed or failed per contract
Unknown outcome due to disconnect or timeout
```

A client timeout after sending `EXEC` does not prove the transaction did not run. A Lua call timing out also does not mean the script was aborted. A pipeline whose response was lost may have applied part or all of its commands.

For non-idempotent operations like incrementing a balance or adding a job, retries need an operation ID and a way to recognize that the request was already applied. You can design a script that checks the operation ID, updates business state, and records a marker within the same Redis scope, provided keys and error paths are handled properly.

Deduplication marker retention must cover the retry and replay window. Marker TTL expiration does not mean an old request can never reappear.

The table below helps choose a reaction:

| Scenario | Can You Retry Immediately? |
|---|---|
| `WATCH` aborts `EXEC` | May retry with fresh read data and a retry limit |
| Explicit `NOSCRIPT` returned | May load or `EVAL` the same script per strategy |
| Argument error before execution | Fix the request; retrying as-is is usually futile |
| `WRONGTYPE` during `EXEC` or script execution | Investigate state and what may already have changed |
| Timeout after sending write command | Need idempotency or reconciliation before deciding |
| Pipeline loses connection | Track each operation; do not assume all commands did not run |

## 12. Lua Scripts Must Be Short and Bounded

While a script executes, other clients cannot interleave commands between its steps. This property is useful for atomic updates, yet it can increase latency across the entire node if the script runs long.

Do not put unbounded loops, full-dataset scans, or arbitrary large-payload processing into request-serving scripts. Bound key counts, element counts, and input byte sizes by contract.

Measure script runtime under worst-case valid data conditions, not just on one small key. Having a Java-side timeout does not create a rollback mechanism or stop the script at the caller's command.

Lua cannot directly call HTTP APIs or join an external database transaction as an atomic part of Redis. If business logic requires both Redis and a database to change together, design the boundary using outbox, idempotency, compensating workflows, or another suitable mechanism.

## 13. Connections and Workflow Thread Safety

Stateful pipelines or transactions must belong to an explicit usage scope. With `JedisPool`, borrow a connection for the entire workflow and return it after finishing sending, reading results, and cleanup.

With Lettuce, the fact that a connection supports concurrent use for regular commands does not mean transactions, `WATCH`, or manual flush mode can be freely shared across requests. Use a dedicated connection or framework-managed mechanism that guarantees isolation.

Do not return a lease before a future using that connection completes. Do not pass the same transaction or pipeline object to multiple threads to queue commands arbitrarily and expect business ordering to hold.

If a framework such as Spring Data Redis manages connections, use the transaction, pipeline, or script APIs within the scope the framework provides. Do not mix a manually created connection with a framework-provided callback and assume they share the same Redis session.

## 14. Choosing a Technique by Problem

| Problem | Commonly Suitable Choice |
|---|---|
| Read many independent keys | Pipeline or bounded async API |
| Write many cache entries without joint atomicity | Bounded-batch pipeline |
| Increment a numeric field | Atomic command such as `INCR` or `HINCRBY` |
| Set a value and TTL | Single command supporting TTL when requirements fit |
| Execute a known set of commands without interleaving | `MULTI`/`EXEC`, inspecting every result for errors |
| Read in Java then write if unchanged | `WATCH` with bounded retries |
| Read–check–write on Redis in one call | Short Lua script with clear inputs and scope |
| Updates across multiple slots or systems outside Redis | Appropriate data modeling or distributed workflow |

Do not choose Lua just because it can do many things. A long script can be hard to test, hard to upgrade, and create hot spots. Do not choose transactions just because the name sounds like database transactions; understand what they guarantee and what they do not do automatically.

## 15. Observability and Verification

Useful metrics include batch size, bytes sent/received, pipeline latency, `WATCH` conflict count, retry count, script duration, `NOSCRIPT` errors, data type errors, and unknown-outcome operation counts.

Verify these scenarios:

1. One command in a pipeline has the wrong type: other results are handled properly, not treated as rolled back.
2. One transaction command hits a runtime error: the system detects that other changes may still have occurred.
3. Two clients simultaneously update a `WATCH`ed key: one attempt aborts and retries with a fresh read.
4. Disconnect after sending `EXEC`: the application does not blindly reapply a non-idempotent side effect.
5. Lua receives an invalid TTL: rejected before incrementing the counter.
6. Script missing from cache: fallback on `NOSCRIPT` runs against the right node.
7. A pipeline contains an `EVALSHA` missing the script alongside already-succeeded commands: does not retry the whole batch causing duplicates.
8. Script keys reside in two different slots: error is caught and data scope is redesigned.
9. Batch or script near valid limits: other workloads' latency stays within acceptable bounds.
10. Connection fails mid-workflow: unknown transaction or flush state is never returned to the shared path.

Pipelining optimizes command exchange; transactions protect a set of commands from interleaving; Lua moves conditional logic into Redis. Keeping these three roles clear, checking every individual result, and designing for unknown timeouts lets Java code be both fast and faithful to the system's data guarantees.