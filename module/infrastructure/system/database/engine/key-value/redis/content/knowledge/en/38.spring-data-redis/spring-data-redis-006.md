# Executing Scripts, Pipelines, and Transactions with SessionCallback

## Objectives and Scope

Within the **Spring Data Redis** chapter, this lesson distinguishes three tools that are frequently confused:

- **Script:** executes logic close to the data, able to read and decide writes within a single execution without interleaving from other clients.
- **Pipeline:** sends multiple commands without waiting for each individual reply to reduce network round trips and I/O overhead.
- **Redis Transaction:** queues commands after `MULTI`, then executes them on `EXEC` according to Redis semantics.

`SessionCallback` is Spring's mechanism for keeping operations within the same session/connection where appropriate. It does not automatically turn arbitrary Java code inside it into a transaction.

After this lesson, you will be able to select the right tool for your requirement, use `RedisScript`, collect pipeline results, structure `MULTI/EXEC` with `SessionCallback`, and handle errors without assuming Redis rolls back like a relational database.

Examples use Java 17 or later and **Spring Data Redis 3.5.x** as the API baseline. Assume a `StringRedisTemplate` configured with an appropriate factory. In a Spring Boot 3.5.x project, use `spring-boot-starter-data-redis` and keep versions managed by Boot's dependency alignment. Examples are meant for practice in an isolated namespace without altering production data.

## 1. Choose by Requirement Rather Than Name

| Requirement | Tool to Evaluate First |
|---|---|
| A single Redis operation already meets the need directly | Use that command directly, such as `SET` with TTL or `HSET` with multiple fields |
| Multiple independent commands needing fewer network waits | Pipeline |
| A group of commands that must execute without interleaving at `EXEC` | `MULTI`/`EXEC` |
| Read state and immediately decide an update inside Redis | Script, or `WATCH` with optimistic transaction |
| Multiple Spring template calls requiring the same session | `SessionCallback` |
| Redis and another database must commit together | System-level coordination design; none of these tools creates a distributed transaction |

Comparing properties:

| Property | Plain `SessionCallback` | Pipeline | `MULTI`/`EXEC` | Script |
|---|---|---|---|---|
| Preserves Spring connection scope | Yes, per callback contract | Yes, via pipeline execution mechanism | Must be ensured; usually via `SessionCallback` | Template handles single execution |
| Reduces waiting per response | Not automatically | Yes | Can batch commands, though primary goal is transaction | Reduces round trips for server-side logic |
| Branch on Redis data within the same operation | Does not prevent races automatically | No while responses are unread | Cannot branch in Java on `QUEUED` commands | Yes, inside the script |
| Isolated from interleaving clients across the logic | No | No | During `EXEC` execution | During script execution |
| Rolls back prior writes on runtime error | No | No | Not like relational DB rollback | Does not roll back commands written before the error |

Underlying semantics are documented in [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/), and [Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).

## 2. What Does SessionCallback Provide?

### 2.1. Same Session, Not Automatic Atomicity

```java
List<Object> result = template.execute(new SessionCallback<List<Object>>() {
    @Override
    public <K, V> List<Object> execute(RedisOperations<K, V> operations) {
        // Operations through this session are bound to the appropriate connection.
        return List.of();
    }
});
```

This snippet has not called `MULTI`, opened a pipeline, or run a script. Other clients can still interleave commands between individual Redis calls inside the callback.

`SessionCallback` is useful when a multi-step protocol must hold connection-scoped state, such as `WATCH`, `MULTI`, `EXEC`, `DISCARD`, and `UNWATCH`. The API contract is documented in [SessionCallback 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/SessionCallback.html).

### 2.2. Use the Provided Operations; Never Mix Access Paths Arbitrarily

Inside the callback, use the supplied `RedisOperations` for the related calls. Do not pull a different factory, another native connection, or a template pointing to another cluster and expect them to belong to the same transaction.

Likewise, do not offload part of the callback onto another thread and expect Spring's thread-bound connection binding to follow automatically. Keep the session scope short, explicit, and synchronous per this imperative API's model.

### 2.3. RedisCallback vs. SessionCallback

- `RedisCallback` receives a `RedisConnection`, suited for low-level commands and raw bytes.
- `SessionCallback` receives `RedisOperations<K,V>`, allowing high-level template operations within the same session.

Both require clear resource ownership. Connections supplied to a callback must never be closed manually or retained for use after the callback returns. Even on a template with configured serializers, low-level commands may still expect raw bytes directly.

## 3. Scripts: Conditional Read-and-Update on the Server

### 3.1. Why GET Followed by DEL in Java Has a Race Condition

Suppose a key stores a lease owner token. Worker A may delete the key only if it still holds A's token.

```text
A GET lock -> token-A
A's lease expires
B acquires lock -> token-B
A DEL lock
```

If A checks and deletes using two separate commands, A can delete B's lock. Pipelining those two commands does not fix the race because pipelining provides no atomic logic region and Java does not even have the `GET` reply yet while enqueueing.

### 3.2. Compare-and-Delete Script

Lua:

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

The script compares and deletes within a single execution, preventing other clients from interleaving between the check and the delete. This example only illustrates owner-token release; it does not solve an expired worker continuing downstream actions after its lease lapsed.

### 3.3. Declaring a Reusable RedisScript

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.data.redis.core.script.RedisScript;

@Configuration(proxyBeanMethods = false)
public class RedisScriptsConfig {
    @Bean
    public RedisScript<Long> compareAndDeleteScript() {
        String lua = """
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """;
        return new DefaultRedisScript<>(lua, Long.class);
    }
}
```

Service:

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class LeaseReleaseService {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> compareAndDeleteScript;

    public LeaseReleaseService(
            StringRedisTemplate redis,
            RedisScript<Long> compareAndDeleteScript) {
        this.redis = redis;
        this.compareAndDeleteScript = compareAndDeleteScript;
    }

    public boolean release(String key, String ownerToken) {
        Long removed = redis.execute(
            compareAndDeleteScript,
            List.of(key),
            ownerToken
        );
        return Long.valueOf(1L).equals(removed);
    }
}
```

This example assumes only one matching `Long` script bean exists for injection. If an application defines multiple scripts with the same result type, use explicit bean names and `@Qualifier`.

In normal execution, `1` means deleted, and `0` means the condition failed or no matching key existed. Connection errors or wrong-type errors must be handled separately rather than silently mapped to "not the owner."

### 3.4. KEYS, ARGV, and Serializers

- `KEYS` holds the key names the script accesses.
- `ARGV` holds input parameters such as tokens, limits, or new values.
- Never concatenate tokens or user inputs directly into Lua source code.
- Pass accessed keys through the `keys` list; do not sneak undeclared key names in via `ARGV` and access them as if declared.

`StringRedisTemplate` uses a String contract convenient for this example. With `RedisTemplate<String, Object>` and another serializer, a token might serialize into bytes that differ from what Lua string comparison expects. Align key serializers, argument serializers, and result types.

Spring provides overloads to customize script serializers. Result types (`Long`, `Boolean`, `List`, or deserialized values) must match what Lua returns. See [Spring Data Redis scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html).

## 4. Script Caching, Script Errors, and Execution Budgets

### 4.1. EVALSHA and Fallback

Spring Data Redis's default executor attempts `EVALSHA` and falls back to `EVAL` when the script is absent from the server's script cache. Reusing a `DefaultRedisScript` bean avoids recomputing the SHA hash unnecessarily on each call.

The server script cache is not durable business data that applications can assume always persists. After node replacements, restarts, or script-cache flushes, expect the server to report missing cached scripts. See [Spring scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html).

When a script runs inside a queued pipeline or transaction, the 3.5 default executor uses the `EVAL` path and returns deferred results so actual results appear when responses are collected later. Never hand-roll an `EVALSHA -> wait for NOSCRIPT -> EVAL` branch in Java while pipeline responses are not yet collected. Reference [DefaultScriptExecutor 3.5](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/core/script/DefaultScriptExecutor.java).

### 4.2. Atomicity Does Not Mean Rollback on Error

```lua
redis.call('SET', KEYS[1], 'started')
redis.call('INCR', KEYS[2])
```

If `KEYS[2]` holds data that cannot be incremented, the error on the second command does not undo `KEYS[1]`. Validate data types and inputs, and order writes carefully to avoid partial invalid states.

Do not place long business logic, unbounded loops, or huge payload processing in Lua just to save round trips. While executing, a script holds server execution per server semantics and can stall other clients. See [Redis Lua execution](https://redis.io/docs/latest/develop/programmability/eval-intro/).

### 4.3. Timeouts Still Leave Uncertain Outcomes

If the client times out after the server already executed the script, the caller's uncertainty does not mean the script never ran. Retrying a counter-incrementing script without a request ID or idempotency check can increment twice.

Scripts also cannot form atomic transactions with HTTP calls or external databases. Moving logic onto Redis does not replace cross-system coordination design.

## 5. Pipelining: Optimizing Independent Commands

### 5.1. The Round-Trip Problem

With synchronous command-by-command calls:

```text
send GET A -> wait for reply
send GET B -> wait for reply
send GET C -> wait for reply
```

With pipelining:

```text
send GET A, GET B, GET C
collect corresponding replies afterward
```

Pipelining reduces individual wait pauses in the application and can cut I/O overhead. It does not make each `GET` cheaper on the server and does not prove the server executed the batch as an atomic business operation. See [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/).

### 5.2. Example Collecting a Batch of GETs

```java
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.nio.charset.StandardCharsets;
import java.util.List;

public class ProfileBatchReader {
    private final StringRedisTemplate redis;

    public ProfileBatchReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> readNames(List<String> keys) {
        if (keys.size() > 200) {
            throw new IllegalArgumentException("Batch too large for this policy");
        }

        return redis.executePipelined((RedisCallback<Object>) connection -> {
            for (String key : keys) {
                connection.stringCommands().get(
                    key.getBytes(StandardCharsets.UTF_8)
                );
            }
            return null;
        });
    }
}
```

The example uses UTF-8 encoding to match `StringRedisTemplate`. If you switch templates or serializers, adjust the key byte conversion or use an appropriate operation path. Never assume low-level callbacks automatically serialize raw Java strings passed directly to `RedisConnection`.

The returned list aligns with the order of `GET` calls in the example; missing keys yield `null` at those positions. Avoid blindly calling `List.copyOf(results)` if you need to preserve null entries.

The threshold of 200 is an illustrative policy, not a universal optimum. Bound total payload bytes and processing time, not only command count.

### 5.3. Why Must the Callback Return null?

`executePipelined` collects command replies into its own list. Any value returned directly by the callback is overridden by those collected results; the callback must return `null` per the pipeline execution contract.

Do not read a temporary `GET` return value inside the callback to branch on subsequent commands. Replies have not been collected at that point. See [Spring Data Redis pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

If Redis already offers a multi-key command like `MGET`, evaluate that first before pipelining. If later commands depend on data from earlier ones, consider a Lua script or properly structured read/write rounds instead of trying to branch on uncollected replies.

### 5.4. Large Batches Have Costs on Both Sides

Both server and client must buffer requests, responses, result objects, and socket buffers. An oversized batch can spike tail latency or RAM consumption even when average throughput looks high.

Split large jobs into bounded batches and cap concurrent batches. Pipelining is not an unbounded queue for masking slow downstreams.

## 6. Redis Transactions and When Results Materialize

### 6.1. MULTI Only Queues Commands

```text
MULTI
HSET demo:{cart:42}:items sku-1 2
EXPIRE demo:{cart:42}:items 900
SET demo:{cart:42}:status OPEN EX 900
EXEC
```

After `MULTI`, commands are queued. When `EXEC` is accepted, queued commands run sequentially without commands from other clients interleaving during that execution phase.

The immediate return value at queue time is not the business result of `HSET` or `SET`. Spring may return `null` from queued calls; actual results are obtained from `exec()` per the API. See [RedisTransactions](https://redis.io/docs/latest/develop/using-commands/transactions/) and [RedisOperations](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisOperations.html).

### 6.2. SessionCallback Keeps the Right Connection Scope

Calling `multi()`, operations, and `exec()` across separate template calls is not safe to assume will stay on the same connection. Use `SessionCallback` to hold the session for multi-step protocols.

Example updating a cart Hash and status with keys sharing a hash tag:

```java
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Duration;
import java.util.List;

public class CartWriter {
    private final StringRedisTemplate redis;

    public CartWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> openCart() {
        return redis.execute(new SessionCallback<List<Object>>() {
            @Override
            @SuppressWarnings({"rawtypes", "unchecked"})
            public List<Object> execute(RedisOperations operations) {
                try {
                    operations.multi();
                    operations.opsForHash().put(
                        "demo:{cart:42}:items", "sku-1", "2");
                    operations.expire(
                        "demo:{cart:42}:items", Duration.ofMinutes(15));
                    operations.opsForValue().set(
                        "demo:{cart:42}:status", "OPEN", Duration.ofMinutes(15));
                    return operations.exec();
                } catch (RuntimeException failure) {
                    try {
                        operations.discard();
                    } catch (RuntimeException cleanupFailure) {
                        failure.addSuppressed(cleanupFailure);
                    }
                    throw failure;
                }
            }
        });
    }
}
```

This example uses raw `RedisOperations` right at the generic callback boundary of the 3.5 API to operate on `StringRedisTemplate` String keys and values; the `@SuppressWarnings` annotation scopes that warning. Library code can wrap this in more strongly typed helpers. Java casts or generics do not alter the connection's serializers.

The cleanup block attempts `DISCARD` if a protocol step throws an exception. If `EXEC` already ran and only the reply was lost, `DISCARD` will not undo the transaction. Cleanup itself can also fail; preserve the original exception and let the adapter handle connection health rather than reporting false success.

### 6.3. Inspect EXEC Results

The returned result list may be converted by Spring according to the driver and serializers. Never assume every element is a String or that every command succeeded merely because the list is non-empty.

When using `WATCH`, distinguish an aborted transaction from one that executed. In the Redis protocol, a `WATCH` conflict makes `EXEC` return a null array/null; Java layers may represent or normalize this state per API. Verify how your adapter reports aborts—never treat an abort as a successful commit.

For a transaction that always queues at least one command like the example above, missing or unexpected results must be investigated. Never blindly retry an entire transaction without knowing whether the previous attempt executed.

## 7. Two Types of Transaction Errors and Rollback Limits

### 7.1. Errors During Queueing

Syntax errors or certain queueing errors mark the transaction as failed, causing `EXEC` to reject execution per Redis rules.

### 7.2. Runtime Errors During EXEC

A command can be syntactically valid yet fail at execution time, such as `HSET` against a key holding a String. Other commands in the transaction still execute; Redis does not roll back prior successful writes.

```text
MULTI
SET demo:{tx-error}:value abc
LPUSH demo:{tx-error}:value item
SET demo:{tx-error}:flag done
EXEC
```

`LPUSH` fails with a wrong-type error, yet you must not assume the two `SET` commands are rolled back. Drivers and Spring translate runtime errors into corresponding result entries or exceptions; inspect server state according to those semantics.

Both error classes and the lack of rollback are documented in [Redis transaction errors](https://redis.io/docs/latest/develop/using-commands/transactions/).

### 7.3. DISCARD Only Clears Unexecuted Queued Commands

`DISCARD` is useful for exiting a queued transaction, not as an undo button after `EXEC`. If cleanup encounters a connection drop, let the resource pool/driver discard or reset the compromised connection; never return a connection with uncertain transaction state back to serve other requests.

Do not equate the word "atomic" in Redis transactions with full relational ACID properties across all dimensions. Evaluate isolation from interleaving, runtime errors, durability, and lost-response outcomes separately.

## 8. WATCH for Optimistic Updates

### 8.1. Read Before MULTI, Check at EXEC

Conceptual flow:

```text
WATCH key
GET key
    -> compute new value in Java
MULTI
SET key new-value
EXEC
```

If a watched key is modified before `EXEC`, the transaction aborts under Redis rules. The application can re-read and retry within bounded limits. Reading and computing the new value must happen before queueing commands inside `MULTI`.

If after reading you decide not to write, clear `WATCH` with `UNWATCH` within the session scope. `EXEC` also clears `WATCH` per Redis semantics. See [WATCH and CAS](https://redis.io/docs/latest/develop/using-commands/transactions/).

### 8.2. Use the Same Session and Appropriate Data Source

`WATCH`, `GET`, `MULTI`, and `EXEC` must run on the right connection. Never `WATCH` on one connection while reading stale data from a replica or writing on another connection and expect the computation to be protected.

Keep the window between `WATCH` and `EXEC` short. Do not make slow HTTP calls or wait for user input during that gap. Under high contention, frequent aborts can drive up cost; a short server-side script or specialized Redis command may fit better.

### 8.3. Confirmed Abort Differs from Indeterminate Outcome

A confirmed `WATCH` conflict is a different state from an `EXEC` timeout. On conflict, that transaction's commands were not applied per transaction semantics. On a timeout after sending `EXEC`, the client may not know whether it ran.

Retry policies must distinguish these two cases. Never lump every exception and abort signal into an infinite "retry transaction" loop.

## 9. @Transactional Does Not Replace SessionCallback in All Scenarios

By default, `RedisTemplate` does not participate in Spring-managed transactions. To enable its transaction support, configure `setEnableTransactionSupport(true)` on the template and ensure an appropriate transaction manager/context is active.

This binds connections through Spring's synchronization mechanism, queueing writes and routing reads as documented. It still does not create an atomic transaction across Redis and JDBC merely because a method has `@Transactional`. See [Spring Redis transaction support](https://docs.spring.io/spring-data/redis/reference/3.5/redis/transactions.html).

Questions to answer before enabling it:

- Which transaction manager controls the method?
- Which templates have transaction support enabled?
- Do commands execute when called or at commit time?
- How are reads routed and executed inside the transaction?
- If the database commits while Redis fails to complete, what reconciles the state?

For a multi-step Redis protocol with local ownership, `SessionCallback` usually makes `MULTI`/`EXEC` or `WATCH` explicit. For cross-system synchronization, use an outbox pattern, idempotency, or an external coordination design beyond a single callback.

## 10. Combining Scripts, Pipelines, and Transactions Deliberately

### 10.1. Multiple Independent Scripts in a Pipeline

You can pipeline multiple script executions when their effects are independent and you want to reduce network wait time. Each script executes atomically on its own; the whole list of scripts does not become one combined atomic region.

Individual script results are unavailable for Java branching inside the pipeline callback. Collect and inspect them after the pipeline finishes. A batch error or timeout can leave partial effects applied; design retries around identifiable intents.

### 10.2. Scripts Inside a Transaction

Spring allows calling scripts inside `SessionCallback`/transactions, but ask whether wrapping with `MULTI` adds any required invariant. When a single script already handles the entire conditional update, adding a transaction may only add complexity.

If you truly need to combine a script with other commands, remember a queued script returns a deferred result rather than an immediate value to Java. Never branch on deferred values when deciding whether to queue further commands.

### 10.3. Do Not Stack Everything Together "To Be Safer"

```text
SessionCallback
    -> pipeline
        -> MULTI
            -> script
```

Layering all mechanisms like this does not automatically increase safety. It multiplies rules around when results appear, nested result unpacking, cleanup paths, and driver limitations. Pick the smallest layer that satisfies your contract and test failure modes.

## 11. Redis Cluster, Hash Tags, and Key Serializers

Keys participating in a multi-key script or transaction must satisfy Redis Cluster hash-slot constraints. For example:

```text
demo:{cart:42}:items
demo:{cart:42}:status
```

Sharing the `{cart:42}` hash tag maps both keys to the same slot. A system-wide summary key with a different tag cannot be pulled into the same transaction simply by putting both inside a `SessionCallback`. See [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Slots are computed over the actual encoded key bytes. If a key serializer transforms String names into different binary bytes, verify hash-tag assumptions against the serialized key bytes.

Cluster pipelining also depends on driver capabilities, commands, and whether keys reside in the same or different slots. Spring Data Redis 3.5 documentation lists specific constraints; start pipeline examples on standalone to separate command semantics from routing behavior. See [Spring pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

Never put every key under one global hash tag just to make transactions easier: that creates a hot slot and defeats shard distribution. Keep atomic boundaries aligned with the aggregate or invariant that genuinely requires protection.

## 12. Testing and Observability

### 12.1. Tests That Verify State Transitions

| Test Case | What to Observe |
|---|---|
| Script with valid vs. invalid token | Deletes only on match; never deletes a newer owner's lock |
| Wrong key type in script | Error propagates and pre-error state is understood accurately |
| Pipelined GET with missing keys | Positions remain aligned and nulls are handled safely |
| Pipeline exceeding policy limit | Rejected before generating unbounded load |
| Transaction with runtime error | No assumed rollback; inspect each key individually |
| `WATCH` modified by competing client | Abort is distinguished from commit and timeout |
| Lost `EXEC`/script reply | No blind write retry; reconciliation/idempotency path exists |
| Multi-slot keys in Cluster | Routing error recognized rather than blamed on serializers or network |

Never run error injection or heavy load scripts against shared Redis instances outside authorized scope. Practice in dedicated namespaces and test environments.

### 12.2. Measure the Right Metrics

For pipelines, measure throughput, batch latency, total request/response bytes, in-flight batches, and JVM memory. For scripts, measure execution duration and latency impact on concurrent clients. For `WATCH`, measure conflict rates, retry counts, and end-to-end completion time.

Compare equivalent operation counts and semantics. A pipeline being faster than sequential `GET`s does not prove it replaces a conditional-update script. A transaction taking fewer round trips does not prove it rolls back on wrong-type errors.

### 12.3. Synthesis Practice

1. Create two owner tokens on a test key at consecutive times. Prove the compare-and-delete script never deletes the newer token using the stale token.
2. Read a batch of keys with a pipeline containing both existing and missing keys. Verify positional alignment.
3. Write three cart-update commands using `SessionCallback` and `MULTI/EXEC`. Inspect resulting keys after success.
4. Intentionally set an incompatible type on one key before the transaction. Observe the error and remaining side effects to confirm rollback limits.
5. Test `WATCH` against a competing client. Record explicit abort handling and bounded retries.
6. Explain why a queued script result cannot be read in Java to branch within the same pipeline.
7. Test a multi-slot key setup on a test Cluster, then redesign aggregate boundaries rather than arbitrarily tweaking key names.

Upon completion, you should be able to answer three distinct questions: whether operations share the intended connection, whether I/O wait time is reduced, and where business invariants are actually enforced. `SessionCallback`, pipelining, and transactions/scripts each solve only their specific piece of the problem.
