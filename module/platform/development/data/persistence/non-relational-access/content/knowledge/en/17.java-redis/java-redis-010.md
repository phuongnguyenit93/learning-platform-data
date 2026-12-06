# Conditional Writes, Counters, and Multi-Step Operations Under Concurrent Access

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications access multiple NoSQL models: document with MongoDB, key-value with Redis, wide-column with Cassandra, and graph with Neo4j. In the **Java and Redis** chapter, the challenge goes beyond calling `GET`/`SET` successfully—it requires sound design when **hundreds of concurrent requests mutate the same key, when operations span multiple steps, or when Redis executes a write whose response back to Java is lost**.

Suppose a service manages carts and inventory:

- Two users concurrently increment `quantity`; if Java does `GET → add → SET`, one update gets overwritten.
- Two requests concurrently create `checkout:order-91`; only the first should establish the decision.
- A product reservation must **check stock, deduct stock, and record an operation ID** inside one proper boundary.
- A counter uses `INCRBY` which applies in Redis, yet an HTTP timeout causes the caller to retry; the counter increments **twice**.
- A Lua script or `MULTI/EXEC` modifies multiple keys on a Redis primary, yet never commits atomically alongside MongoDB, Cassandra, Neo4j, or a payment gateway.

This lesson progresses from simple primitives to **`WATCH`/`MULTI`/`EXEC` and Lua**, covering Java Lettuce, Redis Cluster constraints, TTLs, idempotency, durability, network faults, and concurrency testing. Examples target Redis OSS/Redis-compatible servers supporting the shown features; verify **Redis version, Lettuce version, and topology** before production use.

## 1. Defining Redis Atomicity Boundaries Accurately

Redis's execution model lets **supported single commands** like `INCR`, `HINCRBY`, `SET ... NX`, or `SADD` evaluate conditions and update state **atomically on the processing Redis instance**. This does not turn a sequence of commands sent from Java into one atomic operation.

~~~text
              Request A                           Request B
        GET counter -> "10"                  GET counter -> "10"
        compute 10 + 1                       compute 10 + 1
        SET counter "11"                     SET counter "11"

Expected after two increments: 12
Read-modify-write result: 11 (lost update)
~~~

Replace `GET + SET` with two `INCR counter` calls:

~~~redis
SET counter 10
INCR counter
INCR counter
GET counter
# "12"
~~~

Redis executes both `INCR`s as atomic increments; nothing interleaves between reading and writing **within a single `INCR`**. Yet if Java sends `INCR`, times out, and resends, Redis executes **two increments for a single business intent**. Therefore distinguish:

| Property | Question | Does an Atomic Redis Command Solve It Alone? |
| --- | --- | --- |
| **Single-command atomicity** | Will two concurrent increments lose updates? | Yes, with an appropriate primitive like `INCR` |
| **Multi-step atomicity** | Can checking a condition then modifying multiple fields/keys be interleaved? | No across separate round trips; requires suitable transactions/scripts/Functions |
| **Transaction isolation** | Can another client's command interleave inside `EXEC`? | No, under Redis transaction execution semantics |
| **Rollback on command error** | Does one failing command inside `EXEC` revert prior executed ones? | No; Redis transactions lack ACID-style rollback |
| **Idempotency** | Does resending a command after timeout cause double effects? | Not guaranteed by atomicity alone |
| **Durability** | Do acknowledged writes survive crashes/failovers? | Depends on RDB/AOF, fsync, replication, and failure models |
| **Cross-store transactions** | Do MongoDB + Redis + Cassandra + Neo4j commit together? | No built-in guarantee |

### 1.1. Pick Primitives by Invariant, Not API Preference

| Business Intent | Candidate Redis Primitive | Pitfalls |
| --- | --- | --- |
| Create key only if absent | `SET key value NX` | Races on expiry/eviction; duplicate retries need reconciliation |
| Overwrite only if key exists | `SET key value XX` | Does not verify prior value or version |
| Create with TTL | `SET key value NX EX seconds` | Split `SETNX` then `EXPIRE` can crash midway |
| Increment integer | `INCR`/`INCRBY` | Retries after timeout can double-count |
| Increment Hash field | `HINCRBY` | Does not prevent negative inventory |
| Add element to Set | `SADD` | Deduplicates by member, not system-wide business decisions |
| Deduct stock if sufficient and save decision | Lua/Redis Function or guarded `WATCH` | Must evaluate key scope, script errors, and failovers |
| Read/modify only if key stayed unchanged | `WATCH` + `MULTI`/`EXEC` | Transaction state is connection-bound and aborts under contention |
| Run multiple commands un-interleaved | `MULTI`/`EXEC` | No rollback when a queued command errors at runtime |

**Rule:** first express the invariant as a testable statement—for example, “After every successful request, `available ≥ 0` and each `operationId` reserves at most once”. Only then pick commands, scripts, or data model changes.

## 2. Java Lettuce Connections and Sharing Boundaries

Lettuce supports synchronous, asynchronous, and reactive APIs. The example below uses the **Lettuce synchronous API**. Supply Redis URIs/credentials from secure app configuration, never hardcoded passwords:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("REDIS_URI required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            redis.set("demo:counter", "0");
            Long current = redis.incr("demo:counter");
            System.out.println("Counter = " + current);
        } finally {
            client.shutdown();
        }
    }
}
~~~

In production apps, `RedisClient` typically lives for the whole application lifecycle, with pooling/connection strategies and timeouts tuned to workload. **Never create a fresh client/socket per HTTP request.** The synchronous API blocks calling threads; match your thread model and bound request concurrency. Redis Cluster/Sentinel setups instantiate clients and route differently from this single-instance snippet.

### 2.1. Connections Can Be Shared for Independent Commands, Not Arbitrarily for Transactions

Lettuce's `StatefulRedisConnection` generally supports multiple threads dispatching **single commands** over one connection per client contract. However, `WATCH`, `MULTI`, `EXEC`, and `DISCARD` states are **bound to the Redis connection**, not isolated per Java thread:

~~~text
Thread A                   Same Redis connection                  Thread B
WATCH stock:1  ---------> [connection WATCH stock:1]
MULTI          ---------> [transaction active]
                           [B's SET... gets QUEUED] <------------ SET unrelated
EXEC           ---------> [queue contains commands not from A]
~~~

Never share one connection concurrently across transactions without synchronization. Two safe options are **dedicated connections per transaction** (usually from a suitable pool) or serializing all transactions on a single connection. If a connection times out mid-transaction, never return it straight to a pool before resetting/closing uncertain transaction state.

Simply slapping `synchronized` onto a method never resolves races across **multiple JVMs/pods**: in-process locking protects only threads sharing one monitor; Redis-level conditions must be enforced inside Redis.

### 2.2. Key Naming and Codecs Are Part of Correctness

Examples use String codecs and namespaced keys:

~~~text
cart:{tenant-a:cart-91}
stock:{tenant-a:sku-01}
decision:{tenant-a:sku-01}:<operationId>
rate:{tenant-a:user-12}:2026-11-29
~~~

The `{...}` substring is a **Redis Cluster hash tag**. Keys sharing identical tag contents hash to the same slot, enabling multi-key scripts/transactions on Cluster. Never give every key in the system the same tag if you want to avoid hot slots.

Java services must validate tenants and escape/encode key segments deterministically so distinct identifiers never produce identical keys. Avoid uncontrolled Java object serialization; codecs, versions, and TTLs must be tested across schema changes.

## 3. `SET NX`, `XX`, and TTL: Conditional Writes in One Command

`SET` accepts flags restricting execution to specific conditions:

~~~redis
SET checkout:order-91 "in-progress" NX EX 60
SET session:user-12 "new-value" XX KEEPTTL
~~~

- `NX`: set **only if the key does not exist** when evaluated.
- `XX`: set **only if the key already exists**.
- `EX seconds`/`PX milliseconds`: set expiration atomically on write.
- `KEEPTTL`: preserve existing expiration instead of dropping TTL as plain `SET` does.

**Note:** `XX` is not CAS checking old values or versions. Two clients updating an existing key concurrently can still overwrite each other unless guarded further. Newer Redis releases add value-comparison flags, yet this lesson relies on widely supported options rather than assuming universal server support.

### 3.1. Creating a Key and Attaching TTL Must Be One Operation

**Never write:**

~~~redis
SETNX checkout:order-91 in-progress
EXPIRE checkout:order-91 60
~~~

If Java dies or disconnects **between the two commands**, the key lingers **without a TTL**, sticking state indefinitely. Replace with:

~~~redis
SET checkout:order-91 in-progress NX EX 60
~~~

This is a single atomic command: either the key is created with its TTL or `NX` declines. Still, if the reply drops after Redis applied `SET`, the caller remains uncertain until **inspecting the key and verifying its value/operation ID**; never equate timeout with “definitely not created”.

### 3.2. Lettuce Example

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

boolean createTemporaryCheckout(
        RedisCommands<String, String> redis,
        String orderId,
        String operationId) {

    String key = "checkout:{" + orderId + "}";
    String reply = redis.set(
        key, operationId,
        SetArgs.Builder.nx().ex(60)
    );
    return "OK".equals(reply);
}
~~~

In Lettuce's sync API, when `SET ... NX` declines because the key already exists, the reply is `null`; on creation, it is `OK`. **Never treat `null` as a reason to overwrite blindly**: read back and compare the operation ID to distinguish your own retry from another request holding the lock.

Returning `boolean` is only suitable to illustrate **acknowledged outcomes**. Real APIs must separate write-timeout exceptions from `false`; for critical checkouts, represent `Indeterminate` and reconcile.

### 3.3. TTL Is a Condition That Must Be Tested

~~~redis
TTL checkout:order-91
# -2: key no longer exists
# -1: key exists with no expiration
# >= 0: remaining seconds
~~~

Plain `SET` **strips existing TTLs** unless options like `KEEPTTL` or a new expiry are passed. `INCR` on an existing numeric key typically preserves TTL, yet `INCR` creating a brand-new key **does not attach a TTL**. Never count on a separate `EXPIRE` always running after creation or increments when Java can crash midway.

An expired key can reappear when created anew by another request. If the key tracks “payment processed”, an overly short TTL lets delayed retries execute **a second time** once the dedup marker vanishes. Idempotency marker retention must cover the **entire retry/reconciliation window**, not a default cache TTL.

## 4. Counters: Use Atomic Increments Instead of Read–Modify–Write

Redis provides multiple integer primitives:

| Command | Meaning | Example |
| --- | --- | --- |
| `INCR key` | Increment by 1, initializing missing key at 0 first | `INCR views:sku-01` |
| `DECR key` | Decrement by 1 | `DECR remaining` |
| `INCRBY key amount` | Add signed integer delta | `INCRBY views:sku-01 5` |
| `DECRBY key amount` | Subtract positive integer delta | `DECRBY available:sku-01 3` |
| `HINCRBY key field amount` | Add integer delta to a Redis Hash field | `HINCRBY inventory:sku-01 available -3` |
| `INCRBYFLOAT` / `HINCRBYFLOAT` | Add floating-point delta per Redis representation | Use only when float rounding/serialization fits business rules |

Practical example:

~~~redis
SET views:sku-01 0
INCR views:sku-01
INCRBY views:sku-01 5
GET views:sku-01
# "6"
~~~

Lettuce:

~~~java
Long totalViews = redis.incrby("views:sku-01", 5L);
Long available = redis.hincrby(
    "inventory:sku-01", "available", -3L
);
~~~

`INCR`/`INCRBY` and `HINCRBY` operate on **signed 64-bit integers** per Redis rules, raising errors on non-integers or overflows. On missing keys/fields, they initialize from 0; verify whether that matches business rules. Never let a **missing inventory record** auto-initialize into a negative stock balance.

### 4.1. Atomic Increments Do Not Enforce a “Non-Negative” Invariant

~~~text
available = 2

Request A: HINCRBY inventory available -2 -> 0
Request B: HINCRBY inventory available -2 -> -2
~~~

Both commands are atomic, yet the system oversold inventory. To guarantee “deduct only if `available >= quantity`”, **check and mutate inside one conditional operation** (Lua/Redis Function or `WATCH` + `MULTI`/`EXEC`) instead of:

~~~redis
HGET inventory available
# if >= 2 then ...
HINCRBY inventory available -2
~~~

Two round trips open a gap for concurrent requests to interleave. `MULTI` merely queues commands sequentially; placing `HGET` **inside** `MULTI` prevents Java from reading it to decide whether to queue `HINCRBY` synchronously. You must read prior under `WATCH` or move conditional logic into a script/Function.

### 4.2. Which Counters Tolerate Approximate Counts?

A dashboard `pageViews` counter may allow **at-least-once** or **approximate** counts per SLA; `remainingSeats` or `reservedInventory` governing ticket sales does not. For tolerant metrics, bounding retries or accepting occasional duplicates is a **business choice**, not an automatic Redis property.

If exact unique-event counts are required, log event IDs in an authoritative store and build deduplicated Redis projections. Firing `INCR` on every HTTP request never ensures per-event exactness under client retries or redeliveries.

### 4.3. Avoid Uncontrolled Floating-Point Math for Money

`INCRBYFLOAT` works for imprecise measurements, yet **should never manage financial balances with strict decimal scale**. Use integer minor units when bounds permit, or canonical decimal strings updated in a store supporting exact decimal arithmetic and transactions. Never convert Java `BigDecimal` to `double` expecting penny-exact reconciliation.

## 5. Idempotency: Protecting Intent When Commands Resend

**Atomicity** means a command executes un-interleaved on the Redis primary. **Idempotency** means repeating the same business intent applies its effect at most once. The two concepts are independent:

~~~text
Java                           Redis
 | INCRBY reserved 1              |
 | -----------------------------> | reserved = 11
 |     ACK lost                   |
 | <--------------- X ---------- |
 | timeout, sends INCRBY #2       |
 | -----------------------------> | reserved = 12
~~~

Redis executed **two completely valid atomic commands**, yet the business issued **one reservation request**. Therefore, for operations with harmful duplicate effects, clients must maintain a **stable operation ID** across retries.

Illustrative contract:

~~~java
import java.util.UUID;

record ReserveInventory(
    UUID operationId,
    String tenantId,
    String sku,
    long quantity
) {}

sealed interface ReserveOutcome
    permits ReserveOutcome.Applied,
            ReserveOutcome.Duplicate,
            ReserveOutcome.Rejected,
            ReserveOutcome.Indeterminate {
    record Applied(UUID operationId) implements ReserveOutcome {}
    record Duplicate(UUID operationId) implements ReserveOutcome {}
    record Rejected(String reason) implements ReserveOutcome {}
    record Indeterminate(UUID operationId) implements ReserveOutcome {}
}
~~~

`Duplicate` is valid only when the server proves the **same operation ID and payload** were previously decided. If the same ID arrives with a different payload, reject rather than treating it as a valid retry.

### 5.1. Two Separate Steps “Set Marker Then Increment” Is Insufficient

~~~redis
SET processed:<opId> 1 NX EX 3600
HINCRBY inventory:sku-01 available -1
~~~

If step 1 succeeds and the JVM crashes before step 2, the system marks “processed” without deducting stock. Reversing the order causes double deduction on retry if the JVM crashes between deduction and setting the marker.

**The solution requires one atomic boundary combining precondition check, mutation, and decision recording** (e.g. a script touching same-slot keys in Redis Cluster, or a transaction-capable authoritative store), alongside retention and failover recovery plans.

### 5.2. Deduplication Marker TTL Is Part of the Contract

If callers can retry for 24 hours while `processed:<opId>` expires after 10 minutes, delayed retries re-execute once the marker disappears. No single TTL fits all apps.

Long-lived decision ledgers consume substantial RAM if held in Redis for every command. For long-retention orders or payments, back decisions with an **authoritative store** and use Redis for acceleration instead of keeping markers in RAM indefinitely without capacity planning.

## 6. `WATCH` + `MULTI` + `EXEC`: Optimistic Concurrency

When updates depend on prior reads, `WATCH` monitors keys. If watched keys change before `EXEC`, the transaction **aborts** without applying queued commands:

~~~text
Java A                                  Java B
WATCH inventory:sku-01
HGET available -> 5
                                        HINCRBY available -3 -> 2
MULTI
HINCRBY available -3 (QUEUED)
EXEC -> aborts because key changed
~~~

When Java A re-reads after seeing the abort, it sees only 2 remaining and rejects reserving 3 instead of driving inventory negative.

### 6.1. Proper Flow

~~~redis
WATCH inventory:sku-01
HGET inventory:sku-01 available
# Java reads, checks quantity and business rules

MULTI
HINCRBY inventory:sku-01 available -3
HINCRBY inventory:sku-01 version 1
EXEC
~~~

If a watched key mutates between `WATCH` and `EXEC` (including via eviction/expiry in current Redis versions), `EXEC` returns **null/aborted** per RESP semantics; Lettuce exposes this via `TransactionResult.wasDiscarded()`. Re-read and re-evaluate business rules rather than blindly replaying the same queued commands.

**When aborting early:** call `UNWATCH` before reusing the connection outside a transaction; `EXEC`, `DISCARD`, and closing the connection also clear `WATCH` state per semantics.

### 6.2. `MULTI` Cannot Branch on `HGET` Results Inside the Queue

~~~redis
MULTI
HGET inventory:sku-01 available
HINCRBY inventory:sku-01 available -3
EXEC
~~~

Inside a transaction, Redis **queues commands until `EXEC`**, so Java lacks `HGET`'s value when deciding whether to queue `HINCRBY`. Even if `HINCRBY` drives stock negative, Redis executes it normally. Conditional logic requires `WATCH` before `MULTI` or server-side Lua/Functions.

### 6.3. No Rollback on Execution Errors Inside `EXEC`

~~~redis
SET tx:key "abc"
MULTI
INCR tx:key
SET tx:other "done"
EXEC
~~~

`INCR tx:key` fails because the value is non-numeric, yet `SET tx:other "done"` **still applies**: Redis never rolls back sibling commands when one queued command hits a runtime error during `EXEC`. Queue-time errors before `EXEC` abort the entire transaction per current Redis rules; that is a different case.

Therefore, verify **data types and preconditions** before queuing, recognize concurrent modifications require `WATCH`, and **never rely on rollback** to uphold invariants. When all-or-nothing across complex logic is mandatory, use carefully written Lua/Functions or a datastore with fitting transactions.

## 7. Lettuce: Per-Connection Transactions and Bounded Retries

This example reserves a quantity on Hash `inventory:{tenant-a:sku-01}` when sufficient stock exists. Each attempt uses a **dedicated connection** so no other thread interleaves into `WATCH`/`MULTI` state. Opening a connection per attempt keeps this educational snippet concise; production should use pooling with health checks while guaranteeing each transaction holds exclusive ownership of its connection until completion.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.concurrent.ThreadLocalRandom;

enum ReserveResult {
    APPLIED, NOT_FOUND, INSUFFICIENT, CONTENDED
}

final class WatchInventoryService {
    private final RedisClient client;

    WatchInventoryService(RedisClient client) {
        this.client = client;
    }

    ReserveResult reserve(String key, long requested)
            throws InterruptedException {
        if (requested <= 0) throw new IllegalArgumentException("quantity");

        for (int attempt = 1; attempt <= 3; attempt++) {
            try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                redis.watch(key);
                String rawAvailable = redis.hget(key, "available");
                if (rawAvailable == null) {
                    redis.unwatch();
                    return ReserveResult.NOT_FOUND;
                }

                long available = Long.parseLong(rawAvailable);
                if (available < requested) {
                    redis.unwatch();
                    return ReserveResult.INSUFFICIENT;
                }

                redis.multi();
                // In sync transactions, queued command replies may be null.
                redis.hincrby(key, "available", -requested);
                redis.hincrby(key, "version", 1L);
                TransactionResult tx = redis.exec();

                if (!tx.wasDiscarded()) {
                    // Consider applied only after inspecting EXEC replies
                    // and verifying no runtime errors occurred.
                    if (tx.stream().anyMatch(value ->
                            value instanceof Throwable)) {
                        throw new IllegalStateException(
                            "A command failed during EXEC");
                    }
                    return ReserveResult.APPLIED;
                }
                // WATCH abort: key changed before EXEC.
            }

            if (attempt < 3) {
                Thread.sleep(
                    ThreadLocalRandom.current().nextLong(10, 40));
            }
        }
        return ReserveResult.CONTENDED;
    }
}
~~~

**Limitations of this example to understand before applying:**

- Opening a connection **per attempt** clarifies boundaries yet adds overhead; production needs pooling or dedicated transaction-scoped connection management.
- Always **inspect every `EXEC` reply per your Lettuce version's contract**: `wasDiscarded() == false` only means `WATCH` did not abort—it **does not** prove every queued command succeeded. Checking `Throwable` here is illustrative; production adapters should inspect driver error codes/exceptions precisely.
- `HINCRBY version 1` can error if `version` is wrong-type or overflows; never assume rollback. Initialize/validate schemas upfront or use a pre-validated server-side script.
- Dropping the network after `EXEC` produces an **indeterminate outcome** even without a `TransactionResult`. Because this sample lacks idempotency, never retry reservations after such timeouts without reconciliation.
- 3 attempts and 10–40 ms jitter are **illustrative**. Production APIs need overall deadlines, per-attempt timeouts, cancellation, retry budgets, and metrics—never unbounded sleeps.

### 7.1. Why Must You Re-Read After a WATCH Abort?

~~~text
attempt #1: available 5; wants to reserve 3
between WATCH and EXEC: another request reserves 4 -> available 1
EXEC aborts
attempt #2: re-reads available 1 -> INSUFFICIENT
~~~

Replaying `HINCRBY -3` without re-reading drives `available` negative. Similarly, when updating order status, **re-check business rules** after re-reading: an order that transitioned to `PAID` may no longer be allowed to become `CANCELLED`.

### 7.2. Beware Leftover Transaction State on Exceptions

If an exception occurs after `MULTI` yet before `EXEC`, the connection may remain in transaction mode. With pools, **discard/reset or evict the connection** per pool and driver contracts. If an exception stems from **losing connection right after sending `EXEC`**, never assume Redis rolled back; query the decision record/idempotency key.

In the snippet, `try-with-resources` closes the connection so a dirty socket is never reused, yet closing the socket **never reverts** a transaction Redis already ran. Truth must be verified against server state or recorded decisions.

## 8. Lua: Checking Conditions and Mutating in One Server Execution

Redis executes **Lua scripts** via `EVAL`/`EVALSHA` **without other clients interleaving commands** on the executing server; this fits when a business command needs to:

1. Check whether `operationId` was already processed.
2. Confirm `version` matches and stock is sufficient.
3. Deduct `available` and increment `version`.
4. Record the processed marker so retries with the same ID do not deduct twice.

To avoid multi-key errors in this example, all state for **one SKU** lives in **one Redis Hash**:

~~~redis
HSET inventory:{tenant-a:sku-01} available 8 version 7
# Idempotency field "op:<operationId>" lives in the same Hash.
~~~

Keeping `op:...` markers in the same Hash gives **single-key, single-command updates across fields**. The downside is unbounded Hash growth if long-term deduplication is needed without safe marker cleanup. This model is educational and needs capacity/retention policies before long-term production use.

### 8.1. Script Checking Version, Stock, and Operation ID

Script inputs:

~~~text
KEYS[1] = "inventory:{tenant-a:sku-01}"
ARGV[1] = expectedVersion, e.g. "7"
ARGV[2] = quantity, e.g. "3"
ARGV[3] = operationId, e.g. non-empty UUID string
~~~

~~~lua
-- reserve-inventory.lua: illustrates integers 0..1_000_000_000.
local key = KEYS[1]
local expectedVersion = ARGV[1]
local quantityText = ARGV[2]
local operationId = ARGV[3]

-- Validate positive integer string within safe Lua float range.
local function parseBoundedNonNegative(text)
    if not text or not string.match(text, "^%d+$") then
        return nil
    end
    if #text > 1 and string.sub(text, 1, 1) == "0" then
        return nil
    end
    local n = tonumber(text)
    if not n or n < 0 or n > 1000000000 then
        return nil
    end
    return n
end

if not operationId or operationId == "" or #operationId > 80 then
    return -4 -- BAD_INPUT
end
local quantity = parseBoundedNonNegative(quantityText)
local expected = parseBoundedNonNegative(expectedVersion)
if not quantity or quantity == 0 or not expected then
    return -4
end

local markerField = "op:" .. operationId
local processedQuantity = redis.call("HGET", key, markerField)
if processedQuantity then
    if processedQuantity == quantityText then
        return 2  -- SAME_OPERATION_ALREADY_APPLIED
    end
    return -3     -- SAME_ID_DIFFERENT_PAYLOAD
end

local rawVersion = redis.call("HGET", key, "version")
local rawAvailable = redis.call("HGET", key, "available")
if not rawVersion or not rawAvailable then
    return -1     -- INVENTORY_NOT_FOUND
end

local version = parseBoundedNonNegative(rawVersion)
local available = parseBoundedNonNegative(rawAvailable)
if not version or not available or version >= 1000000000 then
    return -4     -- CORRUPTED_OR_OUT_OF_RANGE
end
if rawVersion ~= expectedVersion then
    return 0      -- VERSION_CONFLICT
end
if available < quantity then
    return -2     -- INSUFFICIENT_STOCK
end

-- Single HSET writes state and marker together on this key.
redis.call("HSET", key,
    "available", tostring(available - quantity),
    "version", tostring(version + 1),
    markerField, quantityText)

return 1          -- APPLIED
~~~

Return codes:

| Code | Application Interpretation |
| ---: | --- |
| `1` | Deducted stock and persisted marker during this run |
| `2` | Same operation ID and quantity already recorded earlier |
| `0` | Current version differs from expected version; re-read/verify rules |
| `-1` | Valid inventory Hash does not exist |
| `-2` | Insufficient `available` |
| `-3` | Operation ID reused with a different quantity |
| `-4` | Input or stored numeric field outside supported domain |

**Why check the marker before checking version?** If the first attempt succeeded (bumping version from 7 to 8) yet its ACK dropped, retrying with the same ID returns `2` rather than falsely reporting a version conflict. **Why save the marker in the same `HSET`?** To avoid updating `available` and having the JVM crash before creating the marker across two Java round trips.

**Deliberate limitations:**

- Numbers cap at `1_000_000_000` because Lua numbers are 64-bit doubles; calling `tonumber` carelessly on arbitrary Int64s loses precision above 2^53. Use different representations/algorithms for huge 64-bit counters or money.
- Protects **operation ID uniqueness only within one Hash/SKU**, not across an **entire tenant or all SKUs**.
- No marker TTL/eviction cleanup here; purging a marker while callers can still retry permits duplicate execution. High-throughput workloads need proper retention and ledger models rather than growing a single Hash forever.
- Writing state and marker in one `HSET` minimizes multi-write partial errors after validation. Still, Redis Lua is **not a rollback transaction**: any runtime error after a write leaves side effects behind. Validate before mutating, avoid error-prone post-write commands, and test OOM/WRONGTYPE.
- Primary atomicity **never guarantees survival across asynchronous failover**. If the script returns `1` yet primary/replica loses data per RDB/AOF/replication policies, both marker and update vanish; never label this exactly-once across every failure.

### 8.2. Invoking Lua via Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.UUID;

long reserveAtomically(
        RedisCommands<String, String> redis,
        String script,
        String inventoryKey,
        long expectedVersion,
        long quantity,
        UUID operationId) {

    Long code = redis.eval(
        script,
        ScriptOutputType.INTEGER,
        new String[] { inventoryKey },
        Long.toString(expectedVersion),
        Long.toString(quantity),
        operationId.toString()
    );
    if (code == null) {
        throw new IllegalStateException("Missing Lua result");
    }
    return code;
}
~~~

`script` is the Lua source above loaded from a controlled, packaged artifact—**never** concatenated from user input. Every key read or written must be passed in `KEYS` per API/server rules; never derive hidden key names from `ARGV` on Redis Cluster.

Production code should map numeric codes to an `enum`/sealed outcome with metadata and emit logs/metrics scrubbing sensitive payloads. When `EVAL` throws or times out, **never map it to `-1`**: the outcome is indeterminate and requires reconciling the marker/authoritative source.

## 9. `EVALSHA`, Script Cache, and Redis Functions

Sending large Lua scripts verbatim via `EVAL` on every request inflates payload bandwidth. Redis offers:

- `SCRIPT LOAD`: registers Lua source and returns its SHA digest.
- `EVALSHA`: runs a cached script by SHA.
- `EVAL`: runs inline script source directly.
- **Redis Functions** (supported versions): deploys managed function libraries invoked via `FCALL`, using a separate administration/deployment model from the script cache.

Redis CLI example:

~~~redis
SCRIPT LOAD "return ARGV[1]"
# Returns SHA digest.
EVAL "return ARGV[1]" 0 hello
# "hello"
~~~

Java Lettuce:

~~~java
import io.lettuce.core.ScriptOutputType;

String lua = "return ARGV[1]";
String sha = redis.scriptLoad(lua);
String echo = redis.evalsha(
    sha,
    ScriptOutputType.VALUE,
    new String[0],
    "hello"
);
~~~

**Never assume the script cache lasts forever.** Across restarts/failovers, flushes, node redirects, or version-dependent cache rules, `EVALSHA` can return `NOSCRIPT`; adapters should safely reload from packaged source or fall back to `EVAL` where appropriate. On Redis Cluster, scripts must be loadable on whichever node handles the target keys.

**Never generate new Lua source per operation ID.** Dynamic parameters belong in `KEYS` and `ARGV`; interpolating UUIDs into Lua source and calling `SCRIPT LOAD` bloats the script cache linearly with requests.

Redis Functions have distinct deployment, replication, and persistence lifecycles per Redis version and config; manage library/function names, versions, rollbacks, and compatibility across nodes. Never switch `EVALSHA` to `FCALL` without verifying server support.

### 9.1. Long Scripts Block Redis

Lua scripts run server-side and block other commands for their duration per Redis's execution model; iterating millions of elements or running heavy commands **spikes p99 latency across all clients**.

Keep loops, payloads, and key counts tiny; measure latency; avoid heavy work inside scripts. Break huge migrations into restartable chunks rather than one giant script. Script kill/restart mechanisms have strict limits once a script has written data, so “just kill slow scripts” is not a safe strategy.

## 10. `MULTI/EXEC`, Lua, Pipelining, and Atomic Commands: Picking the Right Tool

| Need | Preferred Choice | Reason |
| --- | --- | --- |
| Increment a counter | `INCR`, `INCRBY`, `HINCRBY` | Single atomic command, minimal RTTs |
| Create key with TTL if absent | `SET ... NX EX` | Existence check and TTL in one command |
| Add unique member to a Set | `SADD` | Deduplicates members by value |
| Run multiple **pre-validated** commands without branching | `MULTI`/`EXEC` | No other client interleaves during EXEC |
| Read first, confirm unchanged, then update | `WATCH`/`MULTI`/`EXEC` | OCC aborting under contention |
| Check business rules + update in one server round trip | Lua `EVAL` or Function | Logic runs server-side without client GET–SET gap |
| Send many independent commands to cut RTTs | Pipelining/batching | **Does not** create transactions or atomicity |
| Decisions requiring durable cross-store transactions | Authoritative store + saga/outbox | Redis never commits atomically with external stores |

### 10.1. Pipelining Does Not Mean Transactions

~~~text
Pipelining:
  client sends SET a, SET b, INCR c back-to-back
  server may interleave other clients' commands as streams arrive

MULTI/EXEC:
  MULTI
  SET a ...
  SET b ...
  INCR c
  EXEC -> queued commands execute contiguously without interleaving
~~~

**Pipelining** boosts throughput by overlapping network waits, yet fails to protect multi-step invariants or stop lost updates. Async Lettuce dispatching multiple `RedisFuture`s similarly creates no transaction; choose the proper protocol.

### 10.2. Lua Also Lacks Automatic Mid-Script Rollback

A Lua script:

~~~lua
redis.call("SET", KEYS[1], "done")
redis.call("INCR", KEYS[2])  -- Can fail with WRONGTYPE if key holds text.
return 1
~~~

if `INCR` errors, the earlier `SET` **persisted**. Script “atomicity” guarantees no client interleaves during execution—**not rollback of prior writes upon runtime errors**.

Validate types, ranges, and invariants before mutating; minimize error-prone post-write commands (e.g. a single multi-field `HSET` in the inventory script). When business rules demand true multi-record rollback, use an appropriate database or transaction boundary.

## 11. Multi-Key Operations and Redis Cluster Limits

In standalone Redis, `MULTI/EXEC` or a Lua script can reference any keys on that instance. In **Redis Cluster**, data shards across **hash slots**, each served by one primary at a time. Most **atomic multi-key operations** require all target keys in the **same hash slot**; you cannot commit an arbitrary transaction spanning keys across two different primaries atomically.

~~~text
Redis Cluster

Primary A: slots 0..5460          Primary B: slots 5461..10922
  stock:{order-91}                  invoice:{order-92}
  dedupe:{order-91}:op-1            ...
          |
     same hash tag {order-91}
     => same hash slot
~~~

Key examples:

~~~text
cart:{tenant-a:cart-91}
cart-items:{tenant-a:cart-91}
cart-version:{tenant-a:cart-91}

stock:{tenant-a:sku-01}
reserve-decision:{tenant-a:sku-01}:operation-abc
~~~

Keys within each **group** share a hash tag and map to one slot, while **separate groups** do not necessarily share a slot. Using `cart:{tenant-a}` across all carts of a massive tenant turns the whole tenant into a **hot slot**; scope hash tags to the **business unit needing atomicity** (one cart or one SKU), never the whole system.

### 11.1. Cross-Slot Is a Modeling Error, Not a Transient Retry Target

~~~redis
MGET stock:{sku-A} stock:{sku-B}
# On Cluster, two keys in distinct slots raise CROSSSLOT.
~~~

Never handle `CROSSSLOT` by sleeping 10 ms and retrying: the keys still hash to different slots. Instead:

1. Redesign keys/hash tags if that business unit genuinely must update in one slot.
2. Split workflows into **small atomic steps** coordinated via sagas/queues/idempotency when spanning slots.
3. Move invariants requiring joint commits to a **suitable authoritative store** instead of simulating distributed transactions in Java.

Never rely on version-specific cross-slot scripting exceptions (if any exist) as a foundation for distributed transactions. Scripts/Functions and declared keys must respect the routing boundaries of your operating Redis Cluster.

### 11.2. Resharding, MOVED/ASK, and Transient Errors

When slots migrate between nodes, Cluster clients receive routing redirects like `MOVED`/`ASK`. Lettuce's Cluster client supports topology refreshes and redirects per version and configuration; **never build an unbounded retry loop around every command**.

For idempotent reads, retrying after topology shifts carries low risk. For a script or `INCRBY` that executed on Redis while its response dropped, Java cannot tell if it ran; redirecting to another node and resending **is unsafe**. Use operation IDs/decision records and deduplication within the designed boundary.

### 11.3. Lua Atomicity Still Has Boundaries

Our `reserve-inventory.lua` touches **one key**, avoiding multi-slot issues. If extracting the marker into a second key, pass **both keys via `KEYS`** with identical hash tags. Even then, “two keys in one slot” only lets Redis run logic on **one primary**—it **never guarantees survival across failover, rollback on runtime errors, or transactions with external systems**.

## 12. Distributed Locks: `SET NX PX`, Tokens, and Fencing

Some workflows want only one worker processing a resource at a time. Redis is often used for **lease locks**:

~~~redis
SET lock:{job-91} "random-owner-token" NX PX 30000
~~~

Returning `OK` grants the lock key on that Redis instance for a 30-second TTL. Returning null means another owner holds it, and the worker must wait, fail, or retry boundedly.

**Never issue `SETNX` and `EXPIRE` separately** when TTL is critical for liveness. A worker crashing between them leaves an unexpiring lock.

### 12.1. Never `DEL` a Lock Unconditionally

~~~text
T0 Worker A acquires lock, TTL=30s
T1 Worker A pauses 45s (GC/stop-the-world)
T2 Lock TTL expires; Worker B acquires lock with a new token
T3 Worker A wakes up and calls DEL lock
T4 Worker C can now acquire the lock while Worker B is still working
~~~

Release must **compare the owner token and delete atomically**:

~~~lua
-- KEYS[1] = lock key
-- ARGV[1] = random owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Java invokes this short script via `EVAL` with `ScriptOutputType.INTEGER`. Tokens must be unpredictable random strings per **lock acquisition**—never a static `"worker-1"`.

### 12.2. TTL Leases Do Not Block Expired Workers from Downstream Writes

Even if Worker A avoids deleting Worker B's lock, A can still **write to an external database** after its lease expired. If the database accepts requests without validating a token, both A and B corrupt the same record:

~~~text
Worker A acquires lock, starts slow work
     -> A pauses, lock expires
Worker B acquires lock, updates MongoDB
     -> A resumes, overwrites MongoDB with stale state
~~~

For strict invariants, pair with **monotonically increasing fencing tokens validated by the authoritative store**, or use transactions/conditional writes directly on the authoritative store. A random lock token identifies ownership for release—it **is not an ordered fencing token**.

Fencing requires monotonic token generation and ordering checks reliable under your failure model. Redis `INCR` provides atomic counters on a primary yet **does not stop counters from regressing if failover drops un-replicated writes**. For strict mutual exclusion across cluster failures, evaluate stronger consensus/authoritative mechanisms.

**Never rely on a Redis lock as the sole guarantee that a payment executes once.** Payments require provider idempotency keys and durable authoritative ledgers/reconciliation.

## 13. TTL, Eviction, and Rate Limiting Under Concurrency

Redis keys have TTLs and can vanish via expiration or eviction. This directly affects conditional writes and counters.

### 13.1. Fixed-Window Counters: The Race Between `INCR` and `EXPIRE`

Basic fixed-window rate limit pattern:

~~~text
windowKey = rate:{tenant-a:user-12}:minute-123
counter = INCR windowKey
if counter == 1:
    EXPIRE windowKey 60
if counter > limit:
    reject
~~~

Weakness: if Java crashes after the first `INCR` before `EXPIRE`, the key can **never expire**. Moreover, two round trips allow interleaving. To bind count and TTL atomically, use a Lua script:

~~~lua
-- KEYS[1]: rate-limit key for the target window
-- ARGV[1]: validated TTL in seconds
-- ARGV[2]: limit (positive integer)
local ttl = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not ttl or not limit or ttl < 1 or ttl > 3600
   or limit < 1 or limit > 1000000 then
    return -1
end
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
if current > limit then
    return 0  -- OVER_LIMIT
end
return current -- 1..limit
~~~

This is a **fixed-window counter**, not a sliding-window or token-bucket limiter. A client can fire `limit` requests right before a window ends and `limit` right after the next starts, causing boundary **bursts**; for stricter smoothing, use sliding-window or token-bucket models with matching data structures.

Another approach initializes via `SET ... NX EX` plus `INCR`, yet still requires analyzing races and timeout policies. Note this script does not provide per-HTTP-request idempotency: retrying after a timeout increments the counter again even though the script is atomic. Rate limiters often accept that; **business ledgers** do not.

### 13.2. Align TTLs with Window Identity

If `minute-123` is computed from **each JVM's local clock**, clock skew splits requests across different buckets. Standardize time sources and window calculation; if reading server time inside Lua, account for Redis version/script determinism and replication rules.

Tenant/user rate limits need stable key naming, bounded key cardinality, and bounded retention. In distributed APIs, never rely on Java-local `synchronized` blocks since each instance has separate memory and locks.

### 13.3. Eviction Can Purge Markers and Break Assumptions

Under `allkeys-lru` or similar eviction policies, **idempotency markers, counters, or locks** can be evicted under memory pressure, allowing duplicate processing or bypassing limits prematurely. `noeviction` stops Redis from evicting keys automatically, yet **rejects writes with errors** once RAM fills—an availability/capacity trade-off, not a durability guarantee.

For authoritative data or critical decision markers, evaluate memory policies, TTLs, AOF/RDB, replication, backups, and authoritative ownership. Never store “payment charged” markers inside an LRU-evictable image cache.

## 14. Timeouts, Retries, and Failover: Atomicity Is Not Exactly-Once

A Java request can end in multiple ambiguous states:

~~~text
Java                       Redis primary
 | EVAL reserve.lua              |
 | ----------------------------> | applies HSET and marker
 |          response=1           |
 | <------------ X network drop  |
 |
 | Java times out -> did it apply or not?
~~~

If the marker survived in Redis, **re-querying with the same operation ID** proves whether it applied within that key's scope. Yet if the primary crashes and fails over to a lagging replica, both marker and update may be lost under your replication/persistence policy. Distinguish:

- **Command atomicity:** execution boundaries of one command/script/transaction on one Redis server.
- **Idempotency on live state:** checking a persisted operation ID in the surviving Redis dataset.
- **Durability:** what RDB/AOF, fsync, and storage recover after crashes.
- **Failover behavior:** which replica wins promotion and which writes it already received.
- **End-to-end business exactly-once:** requires protocols with the authoritative store and all external side effects—never provided by Redis alone.

### 14.1. Error and Outcome Classification

| Outcome | Signal | Appropriate Behavior |
| --- | --- | --- |
| **APPLIED** | `SET NX` returns `OK`; Lua returns `1`; valid `EXEC` reply | Return success per write policy, record operation ID |
| **ALREADY_DONE** | Existing marker with matching operation ID/payload or Lua `2` | Return previous decision; do not re-execute |
| **CONFLICT** | `WATCH` abort; version mismatch; `NX` held by another key | Re-read, re-check invariants, bounded retry if valid |
| **REJECTED** | Insufficient stock, out-of-range input, unauthorized | Do not retry by default |
| **TRANSIENT** | Connection/routing/cluster recovering | Retry only replay-safe ops within budget |
| **INDETERMINATE** | Timeout post-send where write may have applied | Reconcile; never return NotFound or assume failure |
| **PERMANENT** | WRONGTYPE, bad schema/serialization/ACL | Fix data/config/permissions; never retry infinitely |

Never catch every `RedisException` and return `false`. `null` from `GET` **is a cache miss** only when `GET` actually completed; during a Redis outage, that is a connectivity failure, not proof the key is absent.

### 14.2. RDB/AOF and Replication Protect Different Things

Redis provides RDB snapshots and AOF with configurable fsync policies. In standard primary–replica setups, replication is typically **asynchronous**. A primary can ACK a write that subsequently disappears if failover promotes a replica that had not received it yet.

Commands like `WAIT` (and `WAITAOF` where supported) add evidence that replicas received/persisted up to a point, yet **never convert Redis into a consensus database** or make Redis transactions atomic with MongoDB/Cassandra/Neo4j.

When MongoDB owns `Order` truth, losing an `OrderView` in Redis after failover simply triggers a rebuild within projection-lag SLOs. When Redis is the sole ledger deducting balances or holding confirmed stock, failover write loss is a **business incident**, not a cache miss.

### 14.3. Retrying Within Deadlines and Attempt Caps

Example budget:

~~~text
maxAttempts = 3   (including initial attempt)
totalDeadline = 800 ms

attempt #1 -> WATCH conflict
backoff jitter 10..30 ms
attempt #2 -> WATCH conflict
backoff jitter 20..60 ms
attempt #3 -> APPLIED or return CONFLICT
~~~

These are illustrative only; no universal values fit every service. Every attempt must respect the **remaining request deadline**; driver timeouts must not exceed the overall deadline. When retries exist across Lettuce, services, and API gateways, calculate combined multipliers to prevent **retry amplification**.

**Retry conflicts only after re-reading and confirming business rules still pass.** On write timeouts lacking idempotency/decision verification, resending `INCRBY`, `LPUSH`, or payment actions directly can double-apply effects.

## 15. Cross-Store Boundaries: Redis Never Commits Jointly with MongoDB, Cassandra, or Neo4j

An app might call multiple repositories in one method:

~~~java
// PSEUDOCODE: not a distributed transaction.
mongoOrders.confirm(orderId);
redisStock.decrement(sku, quantity);
cassandraHistory.append(event);
neo4jGraph.linkCustomerOrder(customerId, orderId);
~~~

Suppose MongoDB commits and Redis times out:

- Redis **may have decremented** while the response dropped.
- Cassandra/Neo4j may never have received the event.
- Retrying the entire method can **re-confirm the Order or double-deduct stock**.
- `@Transactional` on one database **never wraps the other databases**.

A safer design picks **one authoritative decision store** per domain, records the decision with `operationId` and an outbox/event in that transaction boundary, and updates downstream projections via idempotent consumers:

~~~text
       Command(operationId)
               |
               v
       Authoritative decision store
          +-- business invariant
          +-- idempotency ledger
          +-- outbox event (within same transaction where supported)
               |
               v
        Event publisher (at-least-once possible)
            |            |            |
            v            v            v
       Redis cache   Cassandra view   Neo4j graph
            |            |            |
         dedupe       dedupe        dedupe
~~~

If Redis genuinely holds **authoritative domain state** (such as TTL-scoped sessions), explicitly document the impact of losing state on crash/failover. For irreversible actions like payments, maintain durable decision ledgers and **reconciliation** with providers.

### 15.1. Sagas Do Not Turn Ambiguous Failures Into Definite Failures

Sagas/compensations coordinate independent steps, yet if `redisStock.decrement` times out ambiguously, firing a compensating increment blindly can corrupt stock further if the decrement never ran. Each step requires an **operation/attempt ID, recorded state, idempotent retries, and state lookup**. Never compensate an indeterminate step without checking actual state.

## 16. Security, Load Limits, and Observability for Concurrent Redis Operations

A concurrency-safe system that lets callers pick arbitrary keys or scripts is still insecure. Java adapters must enforce:

- **Key scoping:** authenticate tenant/user and build keys from validated IDs; never accept raw Redis keys from HTTP bodies.
- **Input validation:** positive quantities within bounds and exact scale; cap value sizes, collection sizes, and field names.
- **ACL/TLS:** grant Redis accounts minimum required commands/keys; never let public APIs trigger `FLUSHALL`, `CONFIG SET`, or arbitrary `EVAL`.
- **Script deployment:** load scripts/Functions from version-controlled artifacts; never interpolate user input into Lua; manage rollbacks and `NOSCRIPT`.
- **Timeouts/backpressure:** cap concurrent connections, queues, script CPU time, Redis command timeouts, and retry budgets.
- **Memory policy:** monitor `used_memory`, evictions, TTLs, and RAM overhead of idempotency markers.
- **Cluster topology:** monitor slot moves, MOVED/ASK, connected replicas, failovers, and same-slot locality.
- **Durability:** monitor AOF/RDB health, replication lag, and restores whenever Redis holds critical state.

### 16.1. Metrics to Collect

| Suggested Metric | Meaning | Anomaly Signal |
| --- | --- | --- |
| `redis_write_attempts_total` by command | Attempt count vs business requests | Retry amplification |
| `redis_cas_conflict_total` | `WATCH` aborts / version mismatches | Hot keys or concurrent stale reads |
| `redis_lua_outcome_total` by return code | Applied, duplicate, conflict, insufficient | Workload shift or invalid inputs |
| `redis_indeterminate_writes_total` | Unreconciled write timeouts | Duplicate-write risk and missing SLA tracking |
| `redis_dedupe_hit_total` | Duplicate operations caught | Message redeliveries or client retries |
| `redis_script_latency_ms` / p99 | Are scripts/Functions blocking server? | Heavy loops, hot keys |
| `redis_command_latency_ms` by command | Actual server/network response speed | Network, I/O, or CPU/eviction pressure |
| `redis_cluster_redirects_total` | MOVED/ASK/slot migrations | Ongoing topology instability |
| `redis_evicted_keys_total` / expirations | Are markers/data vanishing prematurely? | Deduplication/rate-limit integrity at risk |
| `redis_replica_lag` / persistence errors | Risk of failover write loss or restore failures | ACKed writes may not survive crashes |

These are **conceptual metric names**, not literal built-ins exported by Redis/Lettuce. Map them to `INFO`, client telemetry, and your monitoring stack; avoid per-`operationId` or per-key high-cardinality labels. Log operation IDs to access-controlled traces/logs for reconciliation, **never logging tokens, credentials, or sensitive payloads**.

### 16.2. Hot Keys Cannot Be Fixed with Infinite Retries

Suppose 500 requests/sec concurrently call `WATCH cart:{cart-91}`, read the item array, and update:

~~~text
Many requests read the same state n
 -> only one transaction wins
 -> all others abort
 -> simultaneous retries all read n+1
 -> contention spirals and latency collapses
~~~

Fixes depending on invariants: use atomic primitives (`HINCRBY`), short Lua scripts, fewer read-modify-writes, per-key concurrency caps, command serialization queues, or split keys in the data model. **Backoff with jitter** helps, yet cannot substitute for fixing the access pattern.

## 17. Concurrency Testing: Accurate Counting Does Not Mean Once-Only Execution

Java unit tests validate client logic alone; to verify `INCRBY`, `WATCH`, `MULTI/EXEC`, and Lua under real contention, test against a **real Redis server in an isolated test environment**. Use a Redis container or test server matching your target topology, version, memory policy, and ACLs.

### 17.1. Multi-Threaded Counter Test

A baseline test with **N threads**, each incrementing M times without injected timeouts:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class CounterConcurrencyDemo {
    static void run(RedisClient client) throws Exception {
        String key = "test:counter:unique-run-id";
        int threads = 20;
        int operationsPerThread = 100;

        try (StatefulRedisConnection<String, String> setup = client.connect()) {
            setup.sync().set(key, "0");
        }

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        try {
            List<Future<Void>> results = new ArrayList<>();
            for (int t = 0; t < threads; t++) {
                results.add(pool.submit((Callable<Void>) () -> {
                    try (StatefulRedisConnection<String, String> connection =
                             client.connect()) {
                        RedisCommands<String, String> redis = connection.sync();
                        start.await();
                        for (int i = 0; i < operationsPerThread; i++) {
                            redis.incr(key);
                        }
                    }
                    return null;
                }));
            }
            start.countDown();
            for (Future<Void> result : results) {
                result.get(); // Propagate worker-thread failures to test.
            }
        } finally {
            pool.shutdown();
        }

        try (StatefulRedisConnection<String, String> verify = client.connect()) {
            long actual = Long.parseLong(verify.sync().get(key));
            long expected = (long) threads * operationsPerThread;
            if (actual != expected) {
                throw new AssertionError(
                    "expected=" + expected + ", actual=" + actual);
            }
            verify.sync().del(key);
        }
    }
}
~~~

This test expects exactly **2,000 increments when all calls finish cleanly**, and simulates zero lost-ACK retries. Injecting timeouts and automatic retries would exceed the intended business count even though Redis executed every `INCR` atomically.

In CI, isolate test keys per **unique run ID** and delete known keys instead of calling `FLUSHALL`; bound threads/connections to avoid impacting shared Redis. Opening 20 connections here is purely illustrative, not a substitute for pooling and load benchmarks.

### 17.2. Testing WATCH Conflicts

Controlled test sequence:

~~~text
1. Seed inventory: available=5, version=7.
2. Client A WATCH key and HGET available=5.
3. Client B HINCRBY available -4 -> available=1.
4. Client A MULTI, queue HINCRBY available -3, EXEC.
5. Expect EXEC aborted / wasDiscarded=true.
6. Re-read available=1 and confirm A did not deduct 3.
~~~

Do not assert `wasDiscarded=true` alone; assert **final `available` and `version`** to prove zero unintended writes occurred. Also test watched key expiration during wait, queued wrong-type commands, and network disconnects when `EXEC` is sent.

### 17.3. Testing Lua with Duplicate Operation IDs

Initial state:

~~~redis
HSET inventory:{tenant-a:sku-01} available 8 version 7
~~~

Expected matrix:

| Test | Arguments | Return Code | Final State |
| --- | --- | ---: | --- |
| First reservation | `version=7, qty=3, op=A` | `1` | available=5, version=8, marker A=3 |
| Exact retry of A | `version=7, qty=3, op=A` | `2` | Unchanged |
| Replay A with different qty | `version=7, qty=4, op=A` | `-3` | Unchanged |
| Request B with stale version | `version=7, qty=1, op=B` | `0` | Unchanged |
| Request B with current version, too much qty | `version=8, qty=6, op=B` | `-2` | Unchanged |
| Valid Request B | `version=8, qty=2, op=B` | `1` | available=3, version=9 |
| Zero or negative qty | `qty=0 or -1` | `-4` | Unchanged |
| Missing inventory key | `op=C` on missing key | `-1` | Never creates negative stock |

Also test `available="abc"`, oversized versions, duplicate markers, and competing requests with distinct op IDs. **Never write tests checking only return code `1` while skipping final Redis state assertions.**

### 17.4. Testing Timeouts After Server Application

An integration test must drop the **response** after Redis already ran `INCRBY`/Lua; simply closing the client before sending never reproduces the ambiguous failure mode.

~~~text
1. Java sends EVAL reserve-inventory.lua(op=A, qty=3).
2. Redis runs script; network drops response.
3. Java times out -> records Indeterminate(op=A).
4. Client retries SAME op=A.
5. While marker survives, script returns 2 without double-deducting.
6. Repeat with failover to a lagging replica:
   never assume the marker definitely survived; verify the failure model.
~~~

Log **every sent operation ID, observed reply, post-fault Redis state, and total inventory**. Never claim “exactly-once under all failures” when testing solely on a single Redis instance lacking AOF or Cluster/Sentinel failover.

## 18. Decision Table: Which Approach Fits Which Java Problem?

| Problem | Required Guarantee | Recommended Approach | What Else Is Needed |
| --- | --- | --- | --- |
| Approximate page view counts | Atomic increment per request | `INCR`/`INCRBY` | TTL/retention; accept retry overcounting |
| Exact **once-per-event-ID** counter | Dedupe + increment | Lua/Function saving marker and counter together | Marker retention, durability/failover; possibly source event log |
| Create session with TTL | Create only if absent | `SET NX EX` | Auth, TTL, logout/revocation, persistence contract |
| Versioned cart edits | Prevent concurrent overwrites | `WATCH`/`MULTI/EXEC` or Lua CAS | Re-check rules, bounded retries, item identity |
| Deduct single-SKU stock if sufficient | Non-negative + idempotency | Single-SKU Lua/Function or conditional write in authoritative store | Durability, marker scope, stock ownership |
| Multi-SKU order across slots | Consistent order decision | Authoritative store / saga / outbox | No automatic cross-slot Redis Cluster transaction |
| Job processing lock | Short lease, owner token | `SET NX PX` + compare-delete Lua | Source fencing, renewal, crash/failover handling |
| Queue with worker crashes | No lost/double-processed business tasks | Queue with ACK/visibility/recovery | Idempotent consumers, retries, redelivery, persistence |
| Fixed-window rate limiting | Atomic counter + TTL boundary | Lua script on window key | Clock alignment, boundary burst awareness, quota policy |
| Joint updates to MongoDB/Redis/Neo4j | Recoverable workflow outcome | Authoritative store + outbox/events + idempotent consumers | RPO/RTO, reconciliation, and failure drills |

### 18.1. Trade-Offs Among Simplicity, Accuracy, and Throughput

Not every workload needs Lua:

- `INCR` is clear and ideal for simple atomic counter increments.
- `SET NX EX` for “create if absent with TTL” is simpler than building `WATCH`.
- `WATCH` works cleanly when Java needs to read state and compute, though heavy contention causes frequent aborts.
- Lua/Functions save round trips and execute atomic check-and-updates, yet add script maintenance, versioning, testing overhead, and block the server if complex.
- Whenever invariants span services, slots, or regions, **cramming more logic into a Lua script never removes distributed transaction limits**.

Adopt complex mechanisms only when **a concrete correctness, latency, or recovery requirement** cannot be met by simpler primitives.

## 19. Exercise: Concurrent Inventory Reservation API

Design a Java service exposing:

~~~text
POST /inventory/{sku}/reservations
Header: Idempotency-Key: <UUID>
Body: { "quantity": 3 }
~~~

Redis stores `inventory:{tenant:sku}` with `available` and `version`. An `Order Service` uses MongoDB as the authoritative order store. Order events sync to Cassandra (history) and Neo4j (customer–order links).

**Tasks:**

1. **State the invariants:** `available >= 0`; identical `operationId`/payload applies once; `version` increments only on new decisions. Identify the authoritative inventory source.
2. Compare `GET → SET`, `HINCRBY`, `WATCH/MULTI/EXEC`, and Lua across atomicity, RTTs, timeout safety, and retryability.
3. Use Lettuce `SET NX EX` for a temporary marker; race two concurrent threads and explain why `null` differs from a network exception.
4. Implement a `WATCH` flow deducting quantity only when sufficient; handle `TransactionResult.wasDiscarded()`, cap attempts, and inspect every `EXEC` reply.
5. Implement `reserve-inventory.lua` returning `1/2/0/-1/-2/-3/-4`; test duplicate operation IDs, mismatched payloads, and 100-client contention.
6. Move markers into a **separate key**; design Redis Cluster hash tags co-locating inventory and marker in one slot, then evaluate marker **TTL/durability** vs storing in the same Hash.
7. Write a fixed-window limiter setting counter and TTL in one script; explain boundary bursts across adjacent windows.
8. Design token-checked lock release; simulate Worker A pausing past TTL while Worker B acquires the lock; show why **fencing** is still needed at the authoritative store.
9. Drop the ACK after Lua applied; what must the client do on timeout? Describe lookup by `operationId` and what happens if Redis failover loses the marker.
10. Specify **retry budgets, deadlines, and backoff jitter** for the endpoint; track total attempts across driver, service, and gateway to prevent amplification.
11. Trigger `WRONGTYPE` in one queued command inside `EXEC`, inspect sibling queued commands, and demonstrate **lack of rollback**.
12. Attempt a multi-key script across two different Cluster slots; propose key-model improvements or saga/source-of-truth redesigns when co-location is impossible.
13. Measure p95/p99 latency, WATCH abort rates, `EVAL` durations, duplicate rates, and effective throughput comparing WATCH, Lua, and per-key serialization.
14. Determine when Redis is strictly a MongoDB cache/projection vs when using Redis as authoritative inventory demands extra durability/restore/failover guarantees.

A strong solution explains **why two clients cannot violate invariants mid-write**, **why retrying the same command does not double-apply effects**, **what to do on indeterminate writes**, and **exactly which failure classes the design actually survives**.

## 20. Key Principles to Remember

**An atomic Redis command does not make a Java workflow exactly-once.** Use `INCR`/`HINCRBY` for counters, `SET NX EX` to create keys with TTL if absent, and `WATCH`/`MULTI/EXEC` or conditional Lua/Functions when updates depend on prior state checks.

Distinguish **WATCH aborts** from **queued command errors during EXEC**: the former rejects the entire transaction, whereas the latter leaves earlier commands' mutations intact because Redis never auto-rolls back. Lua avoids Java round-trip race gaps by combining check and update, yet **also lacks runtime-error rollback** and demands tight time bounds plus strict key/argument hygiene.

Under concurrent requests, enforce **version, identity, quantity, TTL, and idempotency keys** at the data store rather than relying on JVM-local `synchronized` blocks. In Redis Cluster, keys mutated atomically must generally share **the same hash slot**; invariants spanning multiple slots or datastores require an authoritative decision store and recoverable distributed workflows.

Finally, **Redis ACKs, AOF/RDB persistence, replication, and end-to-end business durability are separate guarantees**. Write timeouts produce `Indeterminate` outcomes, and blindly retrying `INCRBY` corrupts inventory even though `INCRBY` is atomic. Enforce bounded attempts, deadlines, failover tests, metrics, and operation-ID reconciliation.

### Technical Documentation References by Version

- [Redis — Transactions, WATCH/MULTI/EXEC, and transaction errors](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [Redis — SET command (NX, XX, EX/PX, KEEPTTL)](https://redis.io/docs/latest/commands/set/).
- [Redis — INCR, INCRBY, and counters](https://redis.io/docs/latest/commands/incr/).
- [Redis — Lua scripting and atomicity](https://redis.io/docs/latest/develop/interact/programmability/eval-intro/).
- [Redis — Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
- [Redis — Redis Cluster and multi-key/hash slots](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).
- [Redis — Persistence and failover limits](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Lettuce — Transactions/Multi](https://redis.github.io/lettuce/user-guide/transactions-multi/).
- [Lettuce — Lua Scripting](https://redis.github.io/lettuce/user-guide/lua-scripting/).

**Choosing the right Java–Redis operation means choosing provable decision boundaries:** which key holds authority, which preconditions verify atomically on write, which data can tolerate loss, which commands are safe to replay, and when reconciliation is mandatory instead of retrying.
