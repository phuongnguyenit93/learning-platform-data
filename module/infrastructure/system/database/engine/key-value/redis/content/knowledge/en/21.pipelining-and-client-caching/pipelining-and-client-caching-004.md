# Per-Command Errors, Disconnects, and Partial Result Handling in Redis Pipelines and Client-Side Caching

Redis pipelining lets an application send multiple commands **without waiting for each command's reply before sending the next**. This reduces network round-trip overhead, which is very helpful for Java services that read or write hundreds of keys. However, a pipeline **is not a transaction**: the second command can fail while the first and third still execute. If the network drops mid-flight, the application may not even **know which commands executed**, even though Redis has already mutated data.

With **client-side caching**, things are even subtler. Java can store copies of Redis values in JVM memory and receive *invalidation* notifications when data changes. If the invalidation connection drops, the local cache may **miss notifications**, serving stale data if the application merely reconnects without resetting cache state.

This lesson belongs to the **Pipelining and Client-Side Caching** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. It connects directly to key design, TTLs, transactions, Redis Cluster, Java clients, replication, and Redis performance diagnostics.

**After this lesson, you should be able to:**

1. Distinguish **pipelining**, `MULTI/EXEC`, single commands, and client-side caching.
2. Read replies **per command and in exact order**, detecting `WRONGTYPE`, integer errors, ACL errors, or timeouts.
3. Classify states into **confirmed success, confirmed failure, not sent, and unknown outcome** on disconnect.
4. Avoid blindly retrying commands with side effects such as `INCR`, `LPUSH`, `XADD`.
5. Design bounded batches, backpressure, partial-result handling, and reconciliation.
6. Operate Redis client tracking, receive invalidations, handle cache on disconnect/failover, and integrate properly in Java.

## 1. What Problem Does Pipelining Solve?

Suppose an application must read 100 keys over a connection with noticeable network latency.

If done **sequentially**:

```text
Client -> GET k1  -> Redis
Client <- value1  <- Redis
Client -> GET k2  -> Redis
Client <- value2  <- Redis
...
Client -> GET k100 -> Redis
Client <- value100 <- Redis
```

The client waits for the previous command's reply before sending the next command. Total time can be dominated by multiple round trips, aside from Redis execution time.

With a **pipeline**:

```text
Client -> GET k1, GET k2, ..., GET k100 -> Redis
Client <- reply1, reply2, ..., reply100 <- Redis
```

The client does not wait for each reply before sending the next command. Redis still executes each Redis command with its own semantics and returns its corresponding reply, **without merging 100 commands into one atomic command**.

### 1.1. Three Techniques to Distinguish

| Mechanism | Goal | Whole-Group Atomicity | Result |
| --- | --- | --- | --- |
| Single Redis commands like `INCR`, `SET NX` | Specific operation | Per single-command semantics | One reply |
| **Pipeline** | Reduce round-trip waits and network overhead | **No** | One reply per command |
| `MULTI/EXEC` | Queue then execute consecutively upon `EXEC` | Transaction commands are not interleaved by other clients, **no SQL rollback** | List of per-command replies |
| Lua/Redis Functions | Inspect and mutate on the server | No interleaving by other client commands; no rollback on runtime errors | Reply from script/function |

In some clients, a "pipeline" API may **optionally** enable transactions or wrap `MULTI/EXEC`. Therefore check the **actual configuration**, rather than guessing from method names. This lesson covers **non-transactional pipelines**, unless stated otherwise.

### 1.2. Pipelining Does Not Lock Keys

When two clients operate concurrently, commands from another client **can interleave between individual commands of a pipeline**. Pipelining preserves command order on **one connection**, but does not create a single "critical section" around the whole batch.

Example:

```text
Client A pipeline: GET balance; SET balance 100
Client B:          INCR balance

Server order can be:
  A.GET -> B.INCR -> A.SET
```

Therefore, do not use pipelining to implement atomic "read–check–write" under concurrent updates; consider atomic Redis commands, `WATCH`/`MULTI/EXEC`, or appropriate Lua scripts.

## 2. Per-Command Replies: A Second Error Does Not Cancel Other Commands

An error in a normal pipeline **does not automatically stop subsequent commands**. Redis can return an error for that exact slot and continue processing the remaining commands.

Consider three commands sent through the same pipeline:

```redis
SET lab:pipe:004:value abc
INCR lab:pipe:004:value
GET lab:pipe:004:value
```

Corresponding replies semantically:

```text
1. SET  -> OK
2. INCR -> ERR value is not an integer or out of range
3. GET  -> "abc"
```

Explanation:

1. `SET` succeeds; the key holds the string value `"abc"`.
2. `INCR` can only increment strings representing valid integers, so it fails.
3. `GET` still succeeds and reads `"abc"`.

Redis does not roll back `SET` because `INCR` errored. **Partial success** is a normal state in pipelining.

### 2.1. Data to Observe Errors Without Pipelining

To observe Redis command semantics on their own, you can send commands one by one with `redis-cli`:

```bash
redis-cli DEL lab:pipe:004:value
redis-cli SET lab:pipe:004:value abc
redis-cli INCR lab:pipe:004:value
redis-cli GET lab:pipe:004:value
```

This CLI sequence runs **sequentially across separate connections**, **not** a real pipeline demo. It merely shows why one failing command does not block later commands. The Java section below creates a real pipeline over one client connection.

### 2.2. WRONGTYPE Errors Can Also Be Local

```text
Pipeline:
  SET key "hello"     -> OK
  LPUSH key "item"    -> WRONGTYPE
  GET key             -> "hello"
```

`LPUSH` requires a List key; a String is invalid. On a type error, the application should diagnose key/namespace design rather than retrying the exact same command.

## 3. Correlating Replies to Commands by Exact Position

In Redis's request–reply protocol, every command in a pipeline has its own reply. **The order of normal command replies matches the order of commands sent on the same connection**.

Example:

| Position | Command | Reply | Interpretation |
| ---: | --- | --- | --- |
| 0 | `SET k1 a` | `OK` | Wrote `k1` successfully |
| 1 | `INCR k2` | Integer `8` | Incremented `k2` successfully |
| 2 | `LPUSH k1 x` | `WRONGTYPE` | Only this command errored |
| 3 | `GET k1` | `a` | Read `k1` successfully |

Do not strip error elements from the list and assign remaining results by shifted indices. Doing so could mistake `GET k1`'s reply for `LPUSH k1`'s reply.

### 3.1. Do Not Treat Every Reply as a String

Redis has multiple reply types:

- Simple String such as `OK`.
- Integer such as results of `INCR`, `DEL`, or `EXISTS`.
- Bulk String, null reply when a key is absent.
- Array/Map/Set and other structures depending on RESP2/RESP3 and command.
- **Error reply** for a failing command.

In some Java clients, command errors surface as exceptions on an **individual future**; in others, a batch API may throw an exception, preventing easy inspection of the full list. Therefore, to handle **each command**, inspect the client API contract rather than assuming every library returns a `List<Object>` holding both successes and errors.

### 3.2. RESP3 Push Messages Are Not Command Replies

When using **client-side caching over RESP3**, Redis can send **invalidations as push messages**. Push messages can arrive interleaved with replies to commands currently being sent on the same connection.

A compliant RESP3 client must distinguish:

```text
GET key1      -> normal reply
<invalidate>  -> push notification, DOES NOT consume GET key2's reply slot
GET key2      -> normal reply
```

Never write a homemade RESP parser assuming "the i-th incoming message is the result of the i-th command" when push notifications share the connection. Use a client that properly supports RESP3/tracking and invalidation callbacks.

## 4. Error Categories to Classify Before Retrying

Not every error means "Redis did nothing".

| Error Class | Examples | What Is Known | Usually Appropriate Handling |
| --- | --- | --- | --- |
| **Returned Redis command error** | `WRONGTYPE`, `ERR invalid integer` | That command errored; others could run | Fix data/syntax, inspect per command |
| **Missing permission/capability** | `NOPERM`, `unknown command` | Command was rejected | Fix ACL/version, do not retry forever |
| **Business condition failure** | `SET ... NX` returns null | Valid command, condition blocked write | Handle "already exists" branch |
| **Redis busy/resource limit** | OOM, processing timeout | Other commands' outcomes may be unclear | Shed load, check memory, controlled retry |
| **Disconnect or timeout** | Socket reset while awaiting 50 replies | Unconfirmed commands have **uncertain** outcomes | Reconcile/idempotency |
| **Application error** | Bad deserialization, wrong reply cast | Redis may have run the command | Fix decoder; do not infer command failed |

One command returning an error **does not** mean the entire batch failed. A batch-level exception from the driver **does not** prove no commands executed either.

### 4.1. "Rejected" Errors Differ from "Unknown" Timeouts

If a Redis Error Reply arrives for an invalid `INCR`, we know **that command** was rejected by Redis due to bad data. If the client times out without receiving any reply, we **do not know** whether Redis received and processed the command.

These two cases demand completely different retry policies:

```text
Redis reply: WRONGTYPE -> investigate/fix schema, do not retry identically
Network timeout: UNKNOWN -> check if applied or retry idempotently
```

## 5. Disconnect Mid-Pipeline: What Remains Certain?

Suppose a Java application intends to send five commands:

```text
C1 = SET order:42:status pending
C2 = INCR stats:orders
C3 = XADD events:orders * ...
C4 = SET cache:order:42 ...
C5 = GET order:42:status
```

The network drops right after the client receives replies for C1 and C2. Several possibilities exist:

1. Redis only received C1 and C2.
2. Redis received all five commands, executed C3–C5, and the replies were lost.
3. Redis received a partial buffer; some commands remained in application memory or were sent incompletely.
4. The Redis connection closed, yet the server **already processed the complete commands received earlier**.

The application cannot rely on a "socket closed" message alone to tell these cases apart.

### 5.1. Minimum Execution States to Track

| State | Evidence | Handling Rule |
| --- | --- | --- |
| `CONFIRMED_SUCCESS` | Success reply matched to exact command | Do not retry just because a later part of the batch failed |
| `CONFIRMED_ERROR` | Redis error reply / unmet condition received | Handle that command's specific error |
| `NOT_SENT` | Client **proves** command never left to the connection | Can be sent after recovery |
| `UNKNOWN` | Sent or possibly sent, no trustworthy reply received | **Do not blindly retry commands with side effects** |

**Mark `NOT_SENT` only when backed by proof from the client's queue/transport state.** An incomplete future does not prove the command never reached Redis.

### 5.2. Even With a Reply, Distinguish Data Durability

`CONFIRMED_SUCCESS` means Redis reported command success on that connection at that moment; it **does not** necessarily mean the record was fsynced to disk or replicated to every replica. If a primary failover happens immediately afterward, recovery behavior still depends on replication and RDB/AOF.

Command **execution status** and **durability** status should be kept separate in critical business designs.

## 6. Never Assume Missing Trailing Replies Mean "Trailing Commands Didn't Run"

An API may return results for the leading portion of a batch before hitting a network error. Given reliable command correlation, the application knows the replies it received; however:

- Redis may have executed commands at the end of the batch whose replies never reached Java.
- The driver may throw a generic exception without enough detail to match all replies.
- Driver auto-reconnect may start retrying or resending requests according to **library policy**, not business intent.
- A client timeout can happen while Redis is busy; client timeouts **do not** roll back sent commands.

Therefore, never write:

```java
// Semantically wrong:
try {
    sendPipeline(batch);
} catch (Exception e) {
    sendPipeline(batch); // retries everything regardless of how far execution got
}
```

With `INCR`, `LPUSH`, `ZINCRBY`, `XADD`, or multi-command balance/inventory transfers, blind retries can double-increment, insert duplicate items, or emit duplicate events.

## 7. Idempotency: The First Prerequisite for Safe Retries

An operation is **idempotent with respect to desired state** if repeating it with the same intent does not alter the business outcome after the first execution.

| Redis Command | Retry After UNKNOWN Outcome | Notes |
| --- | --- | --- |
| `GET key` | Usually safe to re-read | Value may have changed in the meantime |
| `SET key value` | Can be value-idempotent, **must evaluate concurrency and TTL** | Rewriting may overwrite newer updates or reset TTL |
| `DEL key` | Usually idempotent for "key absent" state | Deleted-count reply may differ; risk if a new key reused the name |
| `SADD key member` | Usually idempotent for membership | 0/1 reply may differ; consider key lifecycle |
| `SET key value NX` | Prevents duplicate writes while key exists | Not a complete replacement for end-to-end exactly-once |
| `INCR`/`INCRBY` | **No** | Can add twice |
| `LPUSH`/`RPUSH` | **No** | Can insert two elements |
| `XADD key * ...` | **No** | Can create two distinct Stream IDs |
| `ZINCRBY` | **No** | Can add score twice |

Do not look solely at command names. Running `SET key value EX 60` a second time can **reset the TTL deadline**, so it may not be idempotent under retention rules. Re-running `SET` after a newer version was written can also cause a **lost update**.

### 7.1. Attaching an Operation ID to Writes

Suppose each payment request has a unique `operationId`. A sound strategy uses an idempotency marker tied to the mutation:

```text
idempotency:{tenant42:order42}:payment-abc
account:{tenant42:order42}:status
```

A Lua script/Function (on the same slot in Cluster) can:

1. Check whether the operation ID has already completed.
2. If completed, return the **previous result** without writing again.
3. Otherwise, validate preconditions and apply the update.
4. Record the marker/result atomically within Redis logic so subsequent retries know the work is done.

**Warning:** naive marker designs also carry pitfalls. Expiring markers too early, writing the marker before the effect succeeds, or spanning multiple non-transactional systems can all break correctness. For critical workflows, keep an idempotency ledger in the primary transactional store along with a reconciliation process.

## 8. Batching Pipelines into Recoverable Units

Pipelining hundreds of thousands of commands at once reduces round trips, yet also increases:

- Client-side command buffering and Redis-side output buffers.
- Replies to read/deserialize before freeing memory.
- Operations left with an UNKNOWN outcome on disconnect.
- Difficulty pinpointing failed commands and retrying only the right ones.
- Duration holding onto connection resources.

**No single batch size is optimal for every system.** Start testing with batches of a few dozen to a few hundred commands, then tune using RTT, payload size, memory, throughput, and p95/p99 latency benchmarks.

### 8.1. Bounded Batches and Backpressure

```mermaid
flowchart TD
    I["List of operations with IDs"] --> B["Split into bounded batches"]
    B --> S["Send pipeline on appropriate connection"]
    S --> R{"Replies received?"}
    R -->|Complete| M["Match results by command ID"]
    R -->|Disconnected| U["Mark in-flight as UNKNOWN"]
    M --> E{"Any per-command errors?"}
    E -->|Yes| C["Classify and handle each command"]
    E -->|No| K["Record completion"]
    U --> Q["Reconcile or idempotent retry"]
    C --> K
    Q --> K
```

A system should bound all of:

1. **Commands per batch**.
2. **Estimated total request/reply bytes**.
3. **Number of batches awaiting replies** (in-flight).
4. **Maximum wait time** before classifying as UNKNOWN.
5. **Retry rate** when Redis or dependencies are overloaded.

For large commands or large replies such as `HGETALL` on a huge Hash, even a small command count can generate massive data volumes. Counting commands alone is insufficient.

## 9. Partial Result Handling Strategy

The goal is not "forcing the whole pipeline into one pass/fail Boolean", but maintaining a **result table keyed by each business operation**.

Example batch:

```text
operationId    command            status
evt-001        SET cache:k1 v1    CONFIRMED_SUCCESS
evt-002        INCR metric:k2     CONFIRMED_SUCCESS
evt-003        LPUSH k1 x         CONFIRMED_ERROR (WRONGTYPE)
evt-004        XADD events * ...  UNKNOWN (lost reply)
evt-005        GET k1             UNKNOWN
```

Workflow:

1. **Identify operations:** each write command carries a corresponding business ID/trace ID.
2. **Correlate replies accurately:** by position/future, never by callback completion order if the library notifies out of order.
3. **Classify errors:** handle failing commands individually; do not assume the batch rolled back.
4. **Separate UNKNOWN:** never lump it into FAILED, avoiding dangerous retries.
5. **Reconcile:** read Redis state or the source of truth and cross-check by operation ID.
6. **Bounded retry:** only for operations proven safe to repeat, using exponential backoff, jitter, and circuit breakers where needed.
7. **Record outcomes:** log/emit metrics per outcome category without exposing payloads/PII.

### 9.1. Do Not Rely on Callback Order as Result Order

Even when Redis returns replies in command order on one connection, Java callbacks may run on different threads and complete after parsing or async logic. Bind `operationId` to the future or record created **before sending**, rather than assuming the first callback to finish corresponds to the first command sent.

### 9.2. When Must the Entire Work Stop?

If one command failing invalidates the remaining commands (for instance, balance wasn't deducted yet a confirmation notice gets sent), independent pipelining is the **wrong design for that invariant**. Wrap the logic in a single atomic command/Lua/transaction where appropriate, or split into a stateful workflow with compensation.

Once an error reply is detected, subsequent commands in the batch **may already have executed**; Java cannot "halt the rest" by throwing an exception after receiving a reply.

## 10. Java Lettuce: Pipelining and Handling Each Future

Lettuce is a Java Redis client with async APIs. Multiple commands can be queued on a connection and flushed together. The example uses a **dedicated connection** so other requests are unaffected.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.TimeUnit;

public final class PipelineErrorsDemo {

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            // Do this ONLY on a dedicated connection, NEVER share with other workers.
            connection.setAutoFlushCommands(false);

            RedisFuture<String> write;
            RedisFuture<Long> badIncrement;
            RedisFuture<String> read;
            try {
                RedisAsyncCommands<String, String> async = connection.async();
                write = async.set("lab:pipe:004:lettuce", "abc");
                badIncrement = async.incr("lab:pipe:004:lettuce");
                read = async.get("lab:pipe:004:lettuce");

                // Send pending buffered commands.
                connection.flushCommands();
            } finally {
                // Always restore setting before reusing the connection.
                connection.setAutoFlushCommands(true);
            }

            // Read results from EACH COMMAND'S FUTURE.
            inspect("SET", write);
            inspect("INCR", badIncrement); // Integer error.
            inspect("GET", read);
        } finally {
            client.shutdown();
        }
    }

    private static void inspect(String name, RedisFuture<?> result) {
        try {
            Object value = result.get(2, TimeUnit.SECONDS);
            System.out.println(name + ": SUCCESS " + value);
        } catch (Exception ex) {
            // A timeout here DOES NOT prove Redis didn't execute the command.
            System.out.println(name + ": ERROR_OR_UNKNOWN " +
                               ex.getClass().getSimpleName());
        }
    }
}
```

On a healthy lab Redis, expected output is `SET` succeeding, `INCR` erroring because `"abc"` is not an integer, and `GET` succeeding with `"abc"`.

**Example limitations:**

- `inspect` only demonstrates the future flow. In production, distinguish **`ExecutionException` wrapping a returned Redis error** from **`TimeoutException`/connection failure with UNKNOWN outcome**, instead of collapsing them into one state.
- A timeout after flush **does not** guarantee a command didn't run. Never blindly retry `INCR` or `XADD`.
- `setAutoFlushCommands(false)` affects **the entire connection**; never call it on a connection shared across threads/requests.
- Check API behavior for your Lettuce version; configure auto-reconnect, request queues, timeouts, and cancellation according to your client policy.
- On disconnect mid-batch, discard/reset the connection in an uncertain state per client procedure; do not assume re-enabling auto-flush fixes everything.

### 10.1. Classifying Futures by Exception

```text
Future completed successfully -> CONFIRMED_SUCCESS
Future completed with Redis error reply -> CONFIRMED_ERROR
Future timed out / disconnected before trustworthy reply -> UNKNOWN
Command definitely never dispatched -> NOT_SENT (only when provable)
```

In Java, many clients wrap Redis errors in `RedisCommandExecutionException` or similar; `ExecutionException` may wrap it. Inspect the **cause** and error message after redacting sensitive data. Never rely on a single exception string to blindly retry everything.

## 11. Spring Data Redis: executePipelined and Results

`StringRedisTemplate` supports pipelining via `executePipelined`. The snippet below illustrates commands **without errors**:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SpringPipelineDemo {
    private final StringRedisTemplate redis;

    public SpringPipelineDemo(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> fetchTwoKeys() {
        return redis.executePipelined((RedisCallback<Object>) connection -> {
            byte[] k1 = "lab:pipe:004:k1"
                .getBytes(StandardCharsets.UTF_8);
            byte[] k2 = "lab:pipe:004:k2"
                .getBytes(StandardCharsets.UTF_8);
            connection.stringCommands().get(k1);
            connection.stringCommands().get(k2);
            return null; // Per pipeline callback contract.
        });
    }
}
```

**Points to verify for your Spring Data Redis version:**

- `executePipelined` collects replies after the callback sends commands; the callback normally must return `null`.
- The library deserializes results via configured serializers; results differ if using `RedisTemplate` with a different serializer config.
- If a command in the pipeline triggers a Redis Error Reply, **some client/template execution paths may throw an exception** instead of returning a full list containing error elements. **Never write critical business logic assuming it always returns a List of all N elements.**
- If you need granular handling of individual failed operations, use a client exposing **individual futures** or a batch API with unambiguous reply/error mapping.
- `executePipelined` does not turn commands into `MULTI/EXEC`.

### 11.1. Do Not Disguise Atomic Check-Then-Write as a Pipeline

Unsafe example:

```java
// Wrong pseudocode:
// Pipeline: GET balance; SET balance (client doesn't know what GET returns yet)
// Cannot decide SET based on an unreceived GET reply.
```

To "read a value and use it to decide a write", answer the concurrency question first. Under contention, use `WATCH`/`MULTI/EXEC` or Lua; if you just need to increment a number, call atomic `INCRBY` directly.

## 12. Deciding Retries by Command Type and Known Outcomes

A safe retry strategy weighs three questions together:

**(1) Is the command idempotent?**

**(2) Does the client know whether the command already executed?**

**(3) Does the command depend on newer data, TTL, or external side effects?**

Example handling a cache update batch:

```text
1. SET cache:product:1 payload-v3 -> CONFIRMED_SUCCESS
2. SET cache:product:2 payload-v3 -> UNKNOWN
3. DEL cache:product:3        -> NOT_SENT
```

For (2), do not blindly overwrite `payload-v3` if the product might have moved to `v4` during the network outage. You can read a **version** or use conditional updates instead of blind overwrites. For (3), if provably never sent, the delete can be dispatched after reconnecting, though you must still consider whether a new key reused that name.

### 12.1. Bounded Retries and Prioritizing Reconnection

General strategy:

```text
attempts <= maxAttempts
delay = min(maxDelay, baseDelay * 2^(attempt - 1)) + jitter
if connectionFailure:
    reconnectAndRevalidateRole()
if operationUnknown:
    reconcileOrRetryOnlyWithIdempotencyGuarantee()
if RedisErrorIsPermanent:
    rejectAndAlert()
```

This is **pseudocode**, not an automatic Redis API. Never dump every error into the same endless backoff loop. A Redis `WRONGTYPE` will not disappear by resending the exact same command and data.

## 13. Client-Side Caching: Why Are Disconnects Especially Dangerous?

**Client-side caching** keeps certain Redis values in application memory—often called an **L1 cache**—to cut the number of reads sent to Redis. With Redis server-assisted client-side caching, Redis **tracks keys the client has read** and sends **invalidation** messages when keys are modified, deleted, or expired per tracking rules.

```mermaid
sequenceDiagram
    participant J as Java L1 cache
    participant R as Redis
    participant W as Other writer
    J->>R: CLIENT TRACKING ON
    J->>R: GET product:42
    R-->>J: value v1
    Note over J: Store v1 in L1
    W->>R: SET product:42 v2
    R-->>J: invalidate product:42
    Note over J: Evict v1 from L1
    J->>R: GET product:42
    R-->>J: value v2
```

Invalidation notifications reduce long-lived stale data **while the tracking channel is healthy** and the client processes notifications properly. They do not turn L1 into a strictly consistent distributed transaction.

### 13.1. Distinguishing Client Cache from Redis Cache

| Layer | Storage Location | Risk When Redis Connection Breaks |
| --- | --- | --- |
| Redis key/value | Redis server memory | Keys may persist; consider failover/persistence |
| **Client L1 cache** | JVM/process memory | May continue serving **stale values** |
| Server-side tracking metadata | Redis tracks keys/clients/prefixes | Bound to connection/tracking mode, not a durable invalidation log |
| Notification channel | RESP3 push or redirect setup | Can **miss notifications** during intermittent connectivity |

Key takeaway: **a successful reconnect does not prove all invalidations were delivered to the application**.

## 14. CLIENT TRACKING: Enabling Tracking and Its Options

Redis supports server-assisted client-side caching starting in Redis 6.0; exact capabilities depend on server version, RESP protocol, and client.

Conceptual syntax:

```text
CLIENT TRACKING ON [REDIRECT client-id] [BCAST] [PREFIX prefix ...]
                   [OPTIN] [OPTOUT] [NOLOOP]
CLIENT TRACKING OFF
CLIENT TRACKINGINFO
```

Key options:

| Mode | Meaning | Note |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Track key reads on the connection by default | Redis sends invalidation when tracked keys change |
| `OPTIN` | Track only read commands explicitly opted in for caching | Uses `CLIENT CACHING YES` per protocol |
| `OPTOUT` | Track by default, with ability to opt out specific reads | Uses `CLIENT CACHING NO` per rule |
| `BCAST` + `PREFIX` | Broadcast invalidations for keys matching prefixes | Does not depend on per-key reads; can generate many messages |
| `REDIRECT` | Send invalidations to another client connection | Needs proper receiver setup, especially in RESP2 |
| `NOLOOP` | Suppress invalidations caused by this client's own writes | Risk of stale L1 if the app doesn't self-invalidate |

Never enable tracking indiscriminately on every pooled connection without knowing how the client handles notifications. Tracking also consumes Redis and network resources.

### 14.1. OPTIN Applies Only to Selected Reads

Conceptual example **on the same connection**:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET product:42
```

In OPTIN mode, `CLIENT CACHING YES` enables tracking for **the next read command** per Redis rules—it does not enable caching permanently for all future commands. When combining pipelining with OPTIN, ensure `CLIENT CACHING YES` sits **immediately before each read command needing tracking** on the exact same connection; never allow other commands to slip in between arbitrarily.

### 14.2. RESP3 and RESP2 REDIRECT

- With **RESP3**, invalidations arrive on the connection as **push messages**. The client needs a suitable callback/dispatcher.
- With **RESP2**, `REDIRECT <client-id>` is typically used to route notifications to a dedicated receiver connection (often via the invalidation Pub/Sub channel where supported), rather than mixing pushes into regular reply framing.
- The receiver connection must stay alive, stay properly subscribed, and handle reconnects independently; reusing an old `CLIENT ID` after a connection rebuild **does not work**.

Protocol mapping and API support vary by client/version. Check the docs for your exact Lettuce/Jedis/Spring Data Redis version instead of hand-parsing notifications as raw text.

## 15. Missed Invalidations on Disconnect: What Must Be Done?

Suppose L1 cache holds `user:42 = v1`:

```text
T0: Java reads Redis -> caches v1
T1: Invalidation connection drops
T2: Client B executes SET user:42 v2
T3: No invalidation reaches Java
T4: Java reconnects, yet L1 still holds v1
T5: Reading L1 unchecked returns stale v1
```

**A reconnect never reliably replays notifications missed while disconnected.** Tracking is not Kafka or a Stream with consumer offsets and durable replay.

### 15.1. Fail-Safe Policy for L1

When the tracking connection drops, changes generation, or can no longer guarantee notifications were all received:

1. **Mark L1 cache untrusted**; stop serving from L1 per required freshness policy.
2. **Invalidate the entire L1 cache** or the cache partition tied to that connection/prefix/tenant. When exact scope is uncertain, flushing the entire affected partition is safer.
3. Establish the new connection and **re-enable tracking/redirect/callbacks**.
4. Ensure tracking is ready **before accepting values to repopulate L1**.
5. Allow the cache to warm up again from fresh Redis reads.
6. Emit `tracking_disconnect`, `l1_flush`, `reconnect`, and `invalidation_lag` metrics if measurable.

**Never** just call `CLIENT TRACKING ON` and keep old entries; while disconnected, the client lost visibility into which keys changed.

### 15.2. Using Cache Generation to Prevent Races

A safer design only caches read results when the tracking connection's **generation** has not changed:

```text
onRedisTrackingDisconnect:
    generation += 1
    l1Cache.clear()
    trackingHealthy = false

onReconnectAndTrackingReady:
    trackingHealthy = true

readForCache(key):
    g = generation
    value = redis.GET(key) // properly tracked request
    if trackingHealthy && g == generation:
        populateWithRaceProtection(key, value)
    return value
```

This pseudocode only addresses **reconnect races**. You still need ordering protection between invalidations and `GET` replies, e.g., per-key versions/tombstones or a battle-tested cache library algorithm. Never assume `generation` alone solves every race while the connection is healthy.

### 15.3. Risk of Invalidation Arriving Before Cache Population

```text
GET key -> Redis returns v1
Writer updates key to v2 -> invalidation for v1
App processes invalidation
Delayed GET callback now puts v1 into L1
=> stale v1 gets stored after invalidation already ran
```

When async callbacks and invalidations run on separate paths, synchronize per key or use an internal generation/version so **an old reply cannot overwrite a newer invalidation**.

A practical approach increments a key version on each invalidation, captures the version when sending `GET`, and populates only if the version still matches when the reply arrives. Those reads and updates require proper synchronization (locks/atomic maps), not just log ordering.

## 16. Does L1 TTL Replace Invalidation?

**Not completely.** A short TTL caps how long data stays stale if an invalidation is missed, but does not guarantee freshness inside the TTL window.

| Policy | Pros | Limits |
| --- | --- | --- |
| TTL-only L1 | Easy to operate | Can be stale until expiry |
| Tracking invalidation | Fast reaction to many Redis changes | Drops messages on disconnect or misconfiguration |
| Tracking + short TTL | Defense in depth | Still needs flush on lost tracking when freshness matters |
| No L1 for critical data | Avoids JVM coherence bugs | Higher round trips / Redis load |
| Versioned cache + invalidation | Useful to block races | More complex, needs reliable version source |

**For authorization, balances, inventory, and consistency-sensitive data**, define clear cache boundaries. Never use stale L1 as the final authority for permissions or transactions unless the architecture proves it safe.

### 16.1. NOLOOP Requires Write-Through Handling

With `NOLOOP`, mutations performed by the client's own connection **may not send invalidations back to that connection**. If the application writes to Redis without deleting/updating L1, the cache goes stale even without any disconnect.

The usual fix is to **invalidate or update L1 on confirmed write success**, while handling UNKNOWN outcomes safely. If a write times out, never assume "not written" and keep old cache; invalidate and re-read.

## 17. Pipelining and Client Caching in Redis Cluster/Replicas

Redis Cluster routes keys by hash slot. One connection to one primary cannot execute commands targeting slots owned by other primaries. A cluster-aware Redis client can split batches by node or reject certain combinations depending on its API.

### 17.1. Reply Ordering in Cluster Is Not Global

Within one node/connection, normal command replies match request order. When a client pipelines to **multiple connections/nodes**, do not assume a combined result list across nodes shares a single completion order or a single snapshot point in time.

To handle correctly, bind each operation to its **node/connection/future/operationId**.

### 17.2. Failover Can Alter State

When a primary changes:

- Some writes that already returned replies may not have reached the replica before failover.
- Old client connections or tracking receivers may close.
- Tracking metadata/notifications may not survive topology changes continuously.
- The client must reroute and **safely restore L1 state**, not merely replay old commands.

If reading from replicas, also consider **replication lag**: re-reading after reconnect may still miss the latest primary write if the endpoint is a lagging replica. Client caching cannot fix asynchronous replication lag.

### 17.3. Do Not Use the Same Connection for Everything

Some clients multiplex multiple requests onto one connection, yet features that mutate connection state (e.g., pipeline auto-flush, Pub/Sub, `CLIENT TRACKING`/`CLIENT CACHING`, `MULTI`) must be coordinated properly.

Use dedicated connections or library abstractions that guarantee safe threading/routing. Avoid letting one request send `CLIENT CACHING YES` while another slips a command in between and tracks the wrong key.

## 18. Timeouts, Reconnects, and Java Driver Policies

Client libraries typically configure:

- Command timeout and connection timeout.
- Auto-reconnect and request queueing while offline.
- Pending command caps.
- Retry/flush policies upon connection failure.
- Event listeners for reconnects, reconnect failures, or topology shifts.
- Client-side caching/tracking notifications (if supported).

**No single default policy fits every business flow.** Auto-reconnect can help cache `GET`s, but must be controlled for `INCR`, `XADD`, and non-idempotent writes.

Some libraries queue commands and flush after reconnect; some fail them immediately; some apply error-time policies. **Verify the docs and chaos-test your exact client version** instead of assuming "the driver handles retries so duplicates are impossible".

### 18.1. Do Not Retry Infinitely When Redis Is Overloaded

```text
Redis slow -> client timeouts -> mass retries
  -> Redis receives extra load -> slower -> more retries
```

This is a failure amplification loop. Use backoff + jitter, cap concurrency/in-flight batches, and consider load shedding or temporary cache/local fallbacks if the data contract allows.

### 18.2. When Must You Fail Closed?

If Redis holds rate limits, authorization state, or transaction idempotency markers, Redis unavailability does not grant permission to **skip the check**. Fail-open vs. fail-closed behavior must be decided upfront by security and product policy, paired with appropriate UX handling.

## 19. Monitoring Errors by Command, Connection, and L1 Cache

An operational dashboard should separate:

| Metric Group | Examples | Helps Detect |
| --- | --- | --- |
| Pipeline batch | batch size, bytes, in-flight | Oversized batches / queue backlog |
| Command result | success, Redis error, unknown | Local logic errors vs. network issues |
| Retry | retry attempts, dedup hits, pending reconciliation | Duplicate work and retry impact |
| Connection | disconnects, reconnects, timeouts, failovers | Unstable network or topology |
| Client caching | L1 hit/miss, invalidation count, L1 flushes, tracking unavailable | Coherence loss |
| Redis server | CPU, memory, output buffers, commandstats, slowlog | Server saturation and giant replies |
| Java client | event-loop delay, pool saturation, deserialization time | JVM-side bottlenecks |

Reference Redis commands:

```bash
redis-cli INFO clients
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
redis-cli CLIENT LIST
```

**Note:** some `CLIENT`/`INFO` commands may be restricted by ACLs or managed services. `SLOWLOG` does not capture full network RTT or Java deserialization time; a slow pipeline is not automatically caused by Redis CPU.

### 19.1. Do Not Log Full Sensitive Payloads

Log operation ID, command name, key/byte counts, error type, node, and duration. Never log tokens, passwords, session secrets, customer data, or raw RESP requests/responses without explicit justification and data-handling authorization.

## 20. Lab: Per-Command Errors and Partial Result Handling

Exercises use only a test Redis and the `lab:pipe:004:` namespace. Several steps require a Java program to build a **real pipeline**; do not confuse typing sequential CLI commands with pipelining.

### Exercise A — Observe a Single-Command Error

```bash
redis-cli DEL lab:pipe:004:value
redis-cli SET lab:pipe:004:value abc
redis-cli INCR lab:pipe:004:value
redis-cli GET lab:pipe:004:value
```

Verify `INCR` errors and the value `abc` remains intact.

### Exercise B — Send a Pipeline with Lettuce

Run the `PipelineErrorsDemo` sample from section 10 against lab Redis. Record each future's outcome:

```text
SET: SUCCESS OK
INCR: ERROR_OR_UNKNOWN <Redis command error>
GET: SUCCESS abc
```

Modify `inspect` into a classification helper:

```text
Redis server error -> CONFIRMED_ERROR
Timeout / lost connection -> UNKNOWN
Normal reply -> CONFIRMED_SUCCESS
```

Compare why all three futures must still be checked independently rather than awaiting only the first future.

### Exercise C — Simulate a Disconnect During Writes

In a **lab Redis where disconnects can be triggered safely**, send a batch of:

```text
SET lab:pipe:004:a x
INCR lab:pipe:004:count
XADD lab:pipe:004:events * eventId evt-1
GET lab:pipe:004:a
```

Trigger a disconnect after flushing but before receiving all replies, using a chaos test mechanism approved by operations. Never run `CLIENT KILL` broadly on production.

Fill in the table:

| Command | Reply Received? | Outcome Certain? | Safe to Retry? |
| --- | --- | --- | --- |
| `SET` | Depends on run | Depends on evidence | Must check version/TTL |
| `INCR` | Depends on run | If reply lost, UNKNOWN | Do not retry blindly |
| `XADD` | Depends on run | If reply lost, UNKNOWN | Do not retry blindly |
| `GET` | Depends on run | Can re-read | Data may have changed |

### Exercise D — Using operationId for Deduplication

Design Lua/Function pseudocode for:

```text
KEYS[1] = count:{tenant42}
KEYS[2] = processed:{tenant42}:evt-1
ARGV[1] = 1
ARGV[2] = evt-1
```

The script must check the marker before incrementing, store the idempotency outcome atomically with the update, and return the corresponding state. Ensure both keys share the **same hash slot**, the marker does not expire before the retry window closes, and request IDs from other tenants cannot collide in the namespace.

### Exercise E — Testing Batch Bounds

Test batch sizes `10`, `50`, and `200` with small payloads, measuring:

- Total duration and p95/p99.
- In-flight future count.
- Per-command latency and deserialization cost.
- Application memory and Redis output buffers.
- Number of commands left UNKNOWN when deliberately disconnecting the lab.

Do not pick the largest batch solely for average throughput; weigh recovery difficulty and peak memory.

### Exercise F — Client Tracking and Missed Invalidations

In an **environment supporting RESP3/client tracking**, use a Java Redis client supporting invalidation callbacks:

1. Enable tracking on a managed connection.
2. Read `lab:pipe:004:tracked` and store in L1.
3. Have another client mutate the key; verify L1 invalidated.
4. Break the **invalidation channel** in a controlled way, then mutate the key again.
5. Reconnect; verify the app **flushes L1 and re-enables tracking before reusing L1**.
6. Simulate a race: slow GET reply, early invalidation; verify the callback does not cache the stale value.

Plain Redis CLI lacks an application event loop handling RESP3 pushes/L1 caching, so do not treat typing `CLIENT TRACKING ON` then `GET` as a sufficient test for missed notifications.

### Exercise G — Verify Consistency After Reconnect

Suppose `lab:pipe:004:tracked` held `v1`, and a writer updated it to `v2` while tracking was disconnected. After recovery, verify:

- Does L1 still return `v1`?
- What does a fresh `GET` from primary return?
- If reading from a replica, is there replication lag?
- Is the cache populated with fresh data and continuing to receive invalidations?
- Do logs/metrics record the L1 flush and reconnect?

### Exercise H — Clean Up Only Lab Keys

Only when certain these keys were created by your lab:

```bash
redis-cli DEL lab:pipe:004:value lab:pipe:004:lettuce lab:pipe:004:k1 lab:pipe:004:k2 lab:pipe:004:a lab:pipe:004:count lab:pipe:004:events lab:pipe:004:tracked
```

Never use `FLUSHALL`, `FLUSHDB`, or unrestricted `CLIENT KILL` to clean up on a shared Redis.

## 21. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "A pipeline equals a transaction." | Pipelining only reduces round trips; no group-wide atomicity |
| "If one command errors, Redis aborts the whole pipeline." | Subsequent commands still normally execute |
| "A batch exception means every command failed." | Many commands may have succeeded or remain UNKNOWN |
| "Redis replies are always Strings." | Replies include integers, bulk strings, nulls, errors, and RESP structures |
| "An invalidation push is the reply to the next GET." | RESP3 pushes must be handled separately |
| "A timeout proves Redis never received the command." | Commands may have executed while replies were lost |
| "Missing the last three replies means the last three commands didn't run." | Server may have run them without all replies arriving |
| "Retrying the whole batch is safe." | `INCR`, `LPUSH`, `XADD` can execute twice |
| "SET is always idempotent in every situation." | TTL, versions, and concurrent writes can alter semantics |
| "An incomplete future means NOT_SENT." | A pending future may already have been processed by the server |
| "Reconnecting alone fixes the cache." | Missed invalidations do not auto-replay |
| "Redis tracking is a durable notification queue." | Tracking is tied to connections, not a durable event log |
| "L1 TTL completely replaces invalidation." | TTL only bounds staleness duration, not real-time freshness |
| "OPTIN enables tracking for all future GETs." | `CLIENT CACHING YES` applies per command per rules |
| "NOLOOP has no coherence risks." | Self-writes to Redis may require self-invalidating L1 |
| "RESP2 and RESP3 receive invalidations identically." | Push/redirect mechanics and client support differ |
| "Cluster is one connection with global reply order." | Multiple nodes/connections require per-operation mapping |
| "A successful Redis reply means fsync on all replicas." | Durability/replication must be verified separately |
| "`executePipelined` guarantees N replies even on Redis errors." | API/driver may throw an exception |
| "Pipelining can read and then decide writes in the same batch." | Client lacks GET data before sending writes |
| "Larger batches are always faster and safer." | Memory, output buffers, p99, and unknown scope all grow |

## 22. Self-Check Questions and Design Scenarios

1. How does pipelining reduce latency? Why does it lack `MULTI/EXEC` atomicity?
2. In a pipeline of `SET k abc`, `INCR k`, `GET k`, what is each command's result?
3. Why maintain command → future → reply mapping? What happens if you drop an error reply and shift indices?
4. How does a RESP3 push invalidation differ from a normal pipeline reply?
5. List the four states `CONFIRMED_SUCCESS`, `CONFIRMED_ERROR`, `NOT_SENT`, `UNKNOWN` and the evidence required to classify each.
6. Why does a post-flush timeout not prove `INCR` didn't execute?
7. What can retrying `XADD stream * ...` after a lost reply do to entry counts?
8. Why isn't `SET key value EX 60` necessarily idempotent under fixed-TTL retention rules?
9. If a 100-command batch receives only the first 50 replies before network loss, can you assume the last 50 didn't run?
10. Does a `WRONGTYPE` error in a pipeline roll back earlier commands?
11. Redis Cluster has three primaries. Why must results be correlated by node/connection and operation ID?
12. Explain backpressure and why reply bytes matter just as much as command count.
13. Write pseudocode handling a Java batch where succeeded commands are recorded, Redis errors are classified, and UNKNOWNs are reconciled.
14. After a timeout, a worker re-sends all `INCR`s in a batch. Propose an event-ID idempotency scheme and note marker TTL limits.
15. Redis returned `OK` for a cache write before failover. What does that prove and not prove about AOF/replicas?
16. What does client-side caching use `CLIENT TRACKING` for? Why can L1 `GET` turn stale after a disconnect?
17. After reconnecting, what steps must complete **before reusing L1 values**?
18. With RESP3, if an invalidation push arrives between two GET replies, how must the client handle ordering?
19. How do `OPTIN` and `NOLOOP` affect client cache correctness?
20. Describe the race "invalidation arrives before GET callback stores value" and one way to block stale population.
21. If an app reads from a replica after reconnecting, why can results still be stale even after flushing L1?
22. Which metrics should be watched to diagnose pipeline timeouts, in-flight backlogs, and lost invalidations?
23. When should you pick Lua/transactions over pipelining for a multi-step business flow?
24. Design a chaos test on a Redis lab: pipeline `INCR`/`XADD`, sever the connection, track UNKNOWN outcomes, and prove retries create no duplicates.

**Key Takeaway:** Pipelining sends multiple commands to cut round trips; it **does not** turn them into a transaction. Each command can succeed or fail independently; disconnects leave unacknowledged commands in an **UNKNOWN** state rather than guaranteed failure. For `INCR`, `LPUSH`, and `XADD`, retries must rely on idempotency/reconciliation instead of blindly repeating the batch. When using Redis client-side caching, invalidations are signals tied to a tracking channel, **not a durable replayable log**: disconnects require invalidating L1, re-establishing tracking, and blocking stale replies from overwriting newer invalidations. In Java, bind each command to a future/operation ID, bound batch sizes, measure memory/latency, and verify disconnect/failover behavior on the exact client and Redis topology before running in production.
