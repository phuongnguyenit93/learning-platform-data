# MULTI, EXEC, WATCH, and Rollback Limitations

A Java application reads remaining seat inventory from Redis, sees `1`, and writes back `0` to reserve the seat. If two requests both read before either writes, both can falsely report a successful reservation. Redis executes `GET` and `SET` atomically **per command**, yet the application's read–check–write sequence is **not atomic**. `MULTI`, `EXEC`, and `WATCH` solve part of this problem; however, Redis transactions **do not roll back all writes if a command fails at execution time**.

This lesson belongs to the **Java and Redis** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module examines how Java applications access NoSQL document, key–value, wide-column, and graph stores using MongoDB, Redis, Cassandra, and Neo4j, covering driver choice, querying, indexing, consistency, transactions, scaling, and error handling. The focus here is the **Redis `MULTI/EXEC/WATCH` protocol in Java**, rollback limits, and producing verifiable outcomes when clients encounter conflicts, timeouts, or failovers.

After this lesson, learners will be able to:

- Distinguish single-command atomicity, non-interleaved execution of a command group, and **rollback** capability.
- Describe the `WATCH → read → MULTI → queue commands → EXEC` lifecycle, alongside `UNWATCH` and `DISCARD`.
- Explain why queue-time errors differ from runtime errors once `EXEC` begins running; inspect per-command replies.
- Use Java Lettuce and Spring Data Redis to preserve the same connection across an optimistic concurrency protocol.
- Design budgeted retries, idempotency, Redis Cluster boundaries, unknown-outcome handling, and deterministic concurrency tests with clear oracles.
- Choose suitable mechanisms when critical authoritative state resides in MongoDB, Cassandra, or Neo4j.

## 1. Three Properties That Should Not All Be Lumped Together as “Transaction”

| Property | How Redis Provides It | What Is Not Guaranteed |
| --- | --- | --- |
| **Single-command atomicity** | `INCR`, `SET NX`, `HINCRBY`, etc. execute as one operation per Redis semantics | Two separate commands from Java do not automatically form one atomic operation |
| **No interleaving during EXEC** | `MULTI/EXEC` runs queued commands contiguously without other clients' commands interleaving while `EXEC` executes | Does not roll back prior successful commands if another command hits a runtime error |
| **Optimistic concurrency** | `WATCH` causes `EXEC` to abort the transaction if watched keys changed under Redis rules | Does not lock keys exclusively and does not guarantee retries will succeed |
| **Durability across failures** | Depends on persistence, replication, `WAIT`, and topology | A successful `EXEC` reply does not mean all replicas/backups persisted the writes |
| **Exactly-once business effect** | Requires operation IDs, markers/ledgers, uniqueness, and reconciliation | Atomic `EXEC` does not make retries after timeouts idempotent |
| **Cross-store atomicity** | Outside Redis transaction scope | MongoDB, Cassandra, Neo4j, and HTTP payments never commit jointly via `MULTI` |

Two-client observation example:

```text
Initial value: inventory:seat:S-42 = "1"

Client A                         Redis                      Client B
   |-- GET seat ----------------->|                           |
   |<------------------------ "1" |                           |
   |                              |<---------------- GET seat --|
   |                              | "1" --------------------->|
   |-- SET seat 0 --------------->|                           |
   |<----------------------- OK   |                           |
   |                              |<---------------- SET seat 0|
   |                              | OK ---------------------->|
   |                              |                           |
   +-- A reports success          +-- seat = 0                +-- B reports success
```

The final value is non-negative, yet the invariant **“only one customer reserves the seat”** was violated. The bug lies in how Java composed the commands, not in the atomicity of `GET` or `SET` themselves.

Before reaching for transactions, always check whether Redis already provides a **dedicated atomic command**. For instance, increment a counter with `INCR` instead of `GET` + `SET`; create only if absent with `SET key value NX`; set a key and TTL together with `SET key token NX PX milliseconds`. For more complex logic requiring reading and computing in Java, `WATCH` becomes useful.

## 2. The MULTI → QUEUED → EXEC Lifecycle

`MULTI` puts a connection into transaction mode. Subsequent commands are **queued** rather than executed immediately; Redis responds with `QUEUED`. `EXEC` tells the server to execute all queued commands sequentially.

```text
MULTI
SET cart:{T-1:O-17}:status CHECKOUT
HSET cart:{T-1:O-17}:meta version 5
EXEC
```

Typical replies:

```text
OK
QUEUED
QUEUED
1) OK
2) (integer) 1
```

Within a single transaction-capable Redis instance/slot:

1. Client sends `MULTI` on **one connection**.
2. Redis queues commands, checking only what can be validated at queue time.
3. `EXEC` executes eligible queued commands sequentially.
4. No other client can interleave a command inside that `EXEC` batch.
5. The server returns an **array of replies in exact queue order**, which may contain runtime error replies.

A point worth emphasizing: `MULTI/EXEC` is not an **undo-log** protocol as people typically expect from relational transactions. If a command fails during `EXEC`, Redis never automatically reverts earlier commands that already succeeded.

### EXEC Does Not Make a Queued GET Immediately Available in Java

The following pseudocode is algorithmically broken:

```text
MULTI
GET inventory:seat:S-42
# Java wants to use the GET result right here to compute a decision
SET inventory:seat:S-42 <read value minus 1>
EXEC
```

A `GET` after `MULTI` is merely **queued**; its actual value only returns inside the `EXEC` response, after Java has already sent every command. If logic must **read first and then decide which commands to queue**, use `WATCH` and read before `MULTI`, or move the check into a server-side Lua script / Redis Function.

### When Is WATCH Unnecessary?

If every command is known upfront and you simply need no other client to observe intermediate state during execution, `MULTI/EXEC` suffices for command-group isolation. Even then, it **does not** eliminate runtime errors, cannot handle mutations dependent on a prior read, and cannot span multiple shards.

For example, two `SET` commands on two same-slot keys can run in one `EXEC`. If one key had its type altered so the second command errors, the group does not roll back. When business rules require “both update or neither updates”, design **preconditions and error bounds** carefully; never infer ACID rollback from the word “transaction”.

## 3. Two Kinds of MULTI/EXEC Errors: Before EXEC and During EXEC

### 3.1. Errors When Queuing Commands

Intentionally passing the wrong number of arguments:

```text
MULTI
SET x
SET y 2
EXEC
```

On modern Redis, `SET x` missing a value is caught at queue time; the transaction is flagged as errored. `EXEC` refuses to execute the queued batch under Redis's queue-time error rules (typically `EXECABORT`). The syntactically valid `SET y 2` **is not executed** simply because it preceded `EXEC`.

This is **one specific reason Redis aborts the whole group**. Never assume every client exception shares the same semantics.

### 3.2. Errors While EXEC Is Executing Commands

Example:

```text
SET metrics:orders "not-a-number"

MULTI
SET import:batch:1:status RUNNING
INCR metrics:orders
SET import:batch:1:lastError BAD_COUNTER
EXEC
```

`INCR` queues cleanly because Redis does not evaluate the stored value at queue time. When `EXEC` runs:

- `SET import:batch:1:status RUNNING` succeeds.
- `INCR metrics:orders` returns an error because the stored string is not a valid integer.
- `SET import:batch:1:lastError BAD_COUNTER` still executes.

**There is no default rollback** for the `SET` commands that succeeded. If Java checks only that “`EXEC` returned a response” without inspecting every reply element, the app may mark a batch successful even though a critical step failed.

| Error Type | When It Happens | What Redis Does | Java Action |
| --- | --- | --- | --- |
| Syntax/arity error at queue time | Before `EXEC` runs the group | `EXEC` refuses the flagged transaction | Fix command; never retry verbatim endlessly |
| Watched key modified | Condition check at `EXEC` | Aborts queued group; executes none of it | Re-read, recompute, bounded retry |
| WRONGTYPE/overflow at execution | Inside one command of `EXEC` | Command errors while sibling commands may run | Inspect every reply; check final state and repair |
| Client loses response after `EXEC` | After client may have sent `EXEC` | Client cannot tell whether transaction ran | `UNKNOWN`, inspect operation ID or source, idempotent retry |
| Redis primary failover | While command/transaction is in flight | Depends on timing and replication state | Verify durability/outcome after election |

**Remember:** “no interleaved commands” (atomic execution) and “able to undo everything” (rollback on failure) are two distinct guarantees.

## 4. DISCARD, UNWATCH, and the Limits of “Canceling”

Redis has three commands whose roles are easily confused:

| Command | When to Use | What It Does | What It Cannot Do |
| --- | --- | --- | --- |
| `DISCARD` | After `MULTI`, before `EXEC` | Flushes queued commands and exits open transaction mode | Undo an `EXEC` that already ran |
| `UNWATCH` | After `WATCH` when aborting the optimistic flow | Clears watched keys on the connection | Undo already-executed writes |
| `EXEC` | After queuing commands | Attempts to run queued commands, checking WATCH if active; ends transaction | Roll back runtime errors across commands |

Example:

```text
MULTI
SET order:O-17:status PAID
DISCARD
GET order:O-17:status
```

The `SET` before `DISCARD` was only queued, so it never took effect. Conversely:

```text
MULTI
SET order:O-17:status PAID
EXEC
DISCARD
```

`DISCARD` after `EXEC` is not an “undo”. The transaction already ended; `DISCARD` here will not reverse `SET`.

**Connection hygiene:** `WATCH`/`MULTI` state is connection-bound. If Java catches an exception and returns a connection still holding transaction state to a pool where it gets reused, the next request suffers unexpected behavior. Code must reset or close/destroy connections in unknown states rather than reusing them carelessly.

## 5. WATCH: Optimistic Locking Instead of Exclusive Locks

`WATCH` monitors one or more keys from invocation until `EXEC`/`UNWATCH`/connection lifecycle end per Redis semantics. If any watched key changes during the monitored window, `EXEC` **aborts the transaction** instead of applying commands based on stale reads.

Proper protocol:

```text
WATCH key1 key2
GET key1
GET key2
  ... Java checks conditions and computes new values ...
MULTI
SET key1 newValue
SET key2 newValue
EXEC
  -> Array of executed results, or transaction aborted due to conflict
```

### Two-Client Timeline

Suppose `inventory:SKU-A = 1`.

```text
Client A                               Redis                       Client B
WATCH inventory ---------------------->|
GET inventory ------------------------->|  -> "1"
                                       |<------ WATCH inventory ----
                                       |<------ GET inventory ------
                                       |"1" ----------------------->
MULTI --------------------------------->|
SET inventory 0 ----------------------->| (QUEUED)
EXEC ---------------------------------->|
  (SET 0 succeeds) <-------------------|
                                       |<------ MULTI --------------
                                       |<------ SET inventory 0 ----
                                       |<------ EXEC ---------------
                                       |(WATCH conflict: abort) ---->
```

A reserves the seat; B **must not report success** simply because B's `SET` returned `QUEUED`. B must distinguish an aborted transaction from a successful `EXEC`, then re-read: if sold out, return `OUT_OF_STOCK`; if stock remains, start a fresh attempt.

### WATCH Does Not Lock Keys

Unlike a mutex, `WATCH` does not block other clients from writing. Other clients can still modify the key, causing the current transaction to abort. Therefore:

- It suits **optimistic concurrency** when contention is low to moderate.
- Never retry infinitely if a key is constantly contested.
- Always re-read and recompute after a conflict—never re-queue values computed from a stale snapshot.
- If a decision depends on **two keys**, watch both keys or redesign into a single aggregate/command with appropriate guarantees.
- Check Redis version rules: since Redis 6.0.9, key expiration events on a watched key can abort transactions; never assume all versions treat expiration identically.

`WATCH` tracks **key state mutations**, not a long-lived snapshot or cross-store lock. Before `MULTI`, multiple `GET`s remain separate reads; if a key changes between reads, `EXEC` protects you by aborting when watched metadata flags a conflict rather than magically re-running reads.

## 6. Java Lettuce: Holding One Connection for WATCH → MULTI → EXEC

Lettuce offers synchronous, asynchronous, and reactive APIs. The example below illustrates an optimistic update on **a single integer key**. Inputs are pre-validated, the key belongs to a test namespace, and the connection is used by a single thread for this protocol.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceOptimisticIncrement {

    public enum Result { APPLIED, ABSENT, RETRY_CONFLICT }

    public static Result incrementExisting(RedisClient client, String key) {
        boolean execMayHaveBeenSent = false;

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // WATCH, GET, MULTI, and EXEC must share the same connection.
            redis.watch(key);
            String raw = redis.get(key);

            if (raw == null) {
                redis.unwatch();
                return Result.ABSENT;
            }

            final long current;
            try {
                current = Long.parseLong(raw);
            } catch (NumberFormatException invalidStoredData) {
                redis.unwatch();
                throw new IllegalStateException("Non-numeric counter value",
                    invalidStoredData);
            }

            final long next = Math.addExact(current, 1L);
            redis.multi();
            redis.set(key, Long.toString(next)); // QUEUED, not yet applied.

            execMayHaveBeenSent = true;
            TransactionResult tx = redis.exec();

            if (tx == null || tx.wasDiscarded()) {
                // Return conflict only when response confirms WATCH-abort.
                return Result.RETRY_CONFLICT;
            }

            // Read SET reply; EXEC response can include error replies.
            Object setReply = tx.get(0);
            if (!"OK".equals(setReply)) {
                throw new IllegalStateException(
                    "EXEC did not confirm SET as OK");
            }
            return Result.APPLIED;
        } catch (RedisCommandTimeoutException | RedisConnectionException ex) {
            if (execMayHaveBeenSent) {
                // EXEC may have executed: never assume transaction aborted.
                throw new UnknownRedisWriteOutcome(key, ex);
            }
            // May retry from the beginning within deadline after error classification.
            throw ex;
        }
    }

    public static final class UnknownRedisWriteOutcome
            extends RuntimeException {
        public UnknownRedisWriteOutcome(String key, Throwable cause) {
            super("Unknown outcome for Redis key: " + key, cause);
        }
    }
}
```

**What this code proves on a successful call:** Redis responded that the transaction group containing `SET` executed without a WATCH conflict. It **does not** prove the value survives all failovers, does not make increments exactly-once if callers retry after timeout, and does not protect side effects outside Redis. Including the key in the exception message is illustrative only; production code must scrub or omit keys containing sensitive data.

### Crucial Lettuce Details

1. **One logical connection for the entire sequence.** Never use a pool where `WATCH`, `GET`, `MULTI`, and `EXEC` could pick different connections.
2. **Never share a connection in MULTI with other requests.** While Lettuce connections can normally be shared concurrently, `WATCH/MULTI` state is **per-connection**, requiring strict isolation.
3. **`QUEUED` is not business success.** Confirm success only when `EXEC` returns verified proof and state satisfies invariants.
4. **Inspect runtime replies.** A multi-command transaction can return both successes and errors.
5. **Protect the unknown branch.** If the client times out after `EXEC` may have been sent, do not call `incrementExisting` again blindly on exception unless idempotency or reconciliation is built in.
6. **Prevent overflow.** `Math.addExact` avoids silently wrapping when `long` overflows; atomic Redis `INCR` is usually superior to this example when merely adding one.

### Should You Write WATCH Manually Just to Increment a Counter?

No—for incrementing a counter, `INCR` is much simpler under concurrent updates:

```java
long updated = redis.incr("views:T-1:home");
```

`INCR` solves lost updates **per execution**, though a retry after a dropped response can still increment twice. `WATCH` shines when Java must read, evaluate complex conditions, and write only if related keys stayed untouched.

## 7. Multi-Key WATCH: Reserving Stock and Writing Conditional Markers

Suppose we reserve one seat and store an idempotency marker by `operationId`:

```text
stock:{T-1:S-42}:remaining        -> "1"
stock:{T-1:S-42}:op:reserve-701   -> (absent key)
```

Both keys use hash tag `{T-1:S-42}` to share a hash slot if production runs Redis Cluster. Conceptual flow:

```text
WATCH stockKey markerKey
GET markerKey
GET stockKey

IF markerKey exists:
    UNWATCH
    verify marker matches the same request/payload
    -> ALREADY_APPLIED or IDEMPOTENCY_CONFLICT

IF stockKey is not a valid integer:
    UNWATCH
    -> INVALID_STORED_DATA

IF stockKey <= 0:
    UNWATCH
    -> SOLD_OUT

MULTI
DECR stockKey
SET markerKey payloadHash
PEXPIRE markerKey retentionMs
EXEC

IF EXEC was WATCH-aborted:
    -> RETRY_CONFLICT; restart from the beginning
ELSE:
    -> inspect all three replies, then confirm state
```

Pre-`MULTI` checks reduce runtime command errors, while `WATCH` catches modifications occurring after reads. **Still, there is no runtime-error rollback**: if `DECR` errors yet `SET marker` runs, the marker gets stored while stock never decremented. Therefore, besides pre-checking types before queuing, the adapter must **inspect every reply**, support repair/reconciliation, and restrict who can write to that key namespace.

Other limitations of this design:

- Markers carry TTLs; after expiry, a replayed old request can look brand new. Retention must cover the promised retry/replay window.
- If a primary failover loses recent writes, both marker and stock can revert from what the client saw confirmed.
- When final booking must live in MongoDB/another store, a Redis transaction does not atomically reserve at that store.
- If a duplicate `operationId` arrives with a different payload hash, return **idempotency conflict**, never treat it as success.
- If `EXEC` loses its response, you cannot know whether the marker was created; reconcile against the marker/source before retrying.

For strict financial or ticketing invariants, Redis can act as an optimization step while the authoritative write uses uniqueness constraints/conditional updates/transactions in the authoritative database paired with **fencing/versions** to block expired-lease workers.

## 8. Spring Data Redis: SessionCallback and Connection Management

In Spring Data Redis, `RedisTemplate` or `StringRedisTemplate` provides convenient abstractions. Since `WATCH`, `MULTI`, and `EXEC` depend on **the same connection**, use `SessionCallback` so operations execute on a properly bound connection.

Example with `StringRedisTemplate`:

```java
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class SpringRedisCompareAndSet {
    private final StringRedisTemplate template;

    public SpringRedisCompareAndSet(StringRedisTemplate template) {
        this.template = template;
    }

    public enum Outcome { APPLIED, CONFLICT, ABSENT }

    @SuppressWarnings({"rawtypes", "unchecked"})
    public Outcome updateIfUnchanged(String key, String expected, String next) {
        return template.execute(new SessionCallback<Outcome>() {
            @Override
            public Outcome execute(RedisOperations operations)
                    throws DataAccessException {
                operations.watch(key);
                Object current = operations.opsForValue().get(key);

                if (current == null) {
                    operations.unwatch();
                    return Outcome.ABSENT;
                }

                if (!expected.equals(current)) {
                    operations.unwatch();
                    return Outcome.CONFLICT;
                }

                operations.multi();
                operations.opsForValue().set(key, next); // Queued.
                List<Object> replies = operations.exec();

                // A successful SET returns "OK"; empty/null list on
                // WATCH-abort depends on adapter version.
                if (replies == null || replies.isEmpty()) {
                    return Outcome.CONFLICT;
                }
                if (!"OK".equals(replies.get(0))) {
                    throw new IllegalStateException(
                        "Unexpected EXEC reply for SET");
                }
                return Outcome.APPLIED;
            }
        });
    }
}
```

This pattern demonstrates the SessionCallback boundary; it does not imply response timeouts roll back. If the Redis driver throws after sending `EXEC`, the app must preserve an **unknown write outcome** path instead of converting it to `CONFLICT`. Never read `redisTemplate.opsForValue().get(...)` **outside the callback** and then start `WATCH` inside, because the state could change in between and the read sits outside the watched protocol.

### Common Spring Pitfalls

- **Do not use JPA/MongoDB `@Transactional` assuming Redis is automatically covered.** Spring transaction managers for MongoDB/JDBC and Redis transactions are separate mechanisms; an annotation never yields cross-store ACID.
- **`RedisTemplate` does not automatically enable MULTI for every command.** Spring Data Redis offers Spring-managed transaction support options; verify exactly which commands participate in the bound connection/transaction.
- **Reads inside MULTI do not return immediate values.** Queued commands resolve on `EXEC`; avoid branching `if` logic on a queued `GET` result.
- **Serializers matter.** With templates other than `StringRedisTemplate`, key/value serializers and transaction reply deserialization must follow the contract; avoid blind casting.
- **Callback and connection lifecycle:** if errors occur mid-`WATCH`/`MULTI`, returning connections cleanly to the pool must be handled. `SessionCallback` cannot undo an already-executed `EXEC`.
- **`ReactiveRedisTemplate`:** requires Reactor `Context`/reactive composition rather than assuming ThreadLocal or imperative connection binding.

When using connection pooling or Spring Data Redis transaction support, verify with real Redis that `WATCH` and `EXEC` share the same logical connection; a two-client contention integration test is far more trustworthy than mocking `SessionCallback`.

## 9. WATCH vs Lua/Redis Functions: Choosing Where Logic Lives

When logic lives **in Java** and requires several reads/computations, `WATCH` enables optimistic concurrency:

```text
Java: WATCH -> GET -> calculate -> MULTI -> SET -> EXEC
                            ^
                      Extra round trips,
                      WATCH-aborts, and retries.
```

When logic is compact, **check–then–act** can move into Redis via Lua scripts or Redis Functions:

```text
Java: EVAL / FCALL (read, check, and write inside server)
                            ^
                    Fewer round trips, yet must
                    maintain scripts and versions.
```

Example script deducting inventory if sufficient stock exists:

```lua
-- KEYS[1]: stock key
-- ARGV[1]: quantity to deduct
local request = tonumber(ARGV[1])
if not request or request < 1 or request % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

local raw = redis.call("GET", KEYS[1])
if not raw then
  return -1  -- stock key not found
end

local stock = tonumber(raw)
if not stock or stock < 0 or stock % 1 ~= 0 then
  return redis.error_reply("INVALID_STOCK_VALUE")
end

if stock < request then
  return 0   -- out of stock, unchanged
end

redis.call("DECRBY", KEYS[1], request)
return 1
```

Within a single Redis node/slot, the script prevents other clients from interleaving between check and update. This can be simpler than `WATCH` when checks are short.

**Yet Lua lacks automatic runtime-error rollback.** If a script mutates one key and a subsequent command hits a type error, the earlier write can persist. Validate inputs before writing, keep scripts short and bounded, and handle unknown outcomes when responses drop. Scripts also do not guarantee durable commits across primary failures.

### Selection Table

| Need | Primary Consideration | Reason |
| --- | --- | --- |
| Increment a number | `INCR`/`INCRBY` | Built-in atomic command |
| Create key if absent | `SET NX` | Check and create in one command |
| Independent commands optimizing RTT | Pipelining | No isolation needed between commands |
| Ordered command group without interleaving | `MULTI/EXEC` | Node-level atomic execution, no auto-rollback |
| Java must compute across multiple keys | `WATCH + MULTI/EXEC` | Detects conflicts, retries on fresh data |
| Compact check/write runnable inside Redis | Lua/Function | Eliminates round trips and read–write windows |
| Writes across shards or MongoDB/Cassandra/Neo4j | Source-store transactions + outbox/saga | Redis has no system-wide ACID transactions |

## 10. Redis Cluster, Replication, and Durability Are Outside Rollback Scope

### 10.1. Cluster: WATCH/MULTI Cannot Span Two Shards

Redis Cluster partitions keys by hash slot. Multi-key operations and transactions must obey cluster constraints—typically requiring related keys in the **same hash slot**.

Example:

```text
inventory:{T-1:S-42}:remaining
inventory:{T-1:S-42}:reservation:op-701
```

Both keys share hash tag `{T-1:S-42}`, routing them to the same slot and enabling multi-key WATCH/transactions/scripts where supported.

Conversely:

```text
inventory:seat:S-42
payment:operation:op-701
```

gives zero guarantee the two keys share a slot. Cluster-aware clients raise `CROSSSLOT` or require redesign. **Never** assume `MULTI/EXEC` commands become cross-shard atomic simply because one Java Redis client dispatches them.

Never tag every key of a large tenant with one single hash tag just to permit transactions: that easily creates a **hot slot** and ruins cluster load balancing. Pick the smallest aggregate boundary requiring atomicity and let unrelated flows distribute across slots.

### 10.2. WATCH Is Affected by Failover

Standard Redis replication is **asynchronous**. An `EXEC` that succeeded on the primary may not have reached the newly elected replica prior to failover, depending on topology/persistence/timing.

Thus two independent questions exist:

1. **Concurrency:** between `WATCH` and `EXEC`, while the primary stays up, are competing writes detected?
2. **Durability:** after primary failover, does the ACKed state still exist?

Getting #1 right does not solve #2. For critical reservations or ledgers, use an authoritative store with stronger durability or pair with fencing, idempotency, and reconciliation.

### 10.3. WAIT Does Not Turn EXEC into Consensus

```text
MULTI
SET order:{T-1:O-17}:state PAID
SET order:{T-1:O-17}:version 5
EXEC
WAIT 1 1000
```

`WAIT 1 1000` waits up to the timeout for a specified number of replicas to acknowledge replication progress for prior writes on that connection per Redis semantics. **Check the returned replica count**; getting `0` means zero replicas confirmed. Even receiving `1` does not guarantee consensus, linearizability, or absolute durability across every failover.

AOF/RDB policies, fsync settings, replica placement, Redis Sentinel/Cluster topology, and node crash timing all factor into durability. Never equate `MULTI/EXEC` with a relational database's consensus/rollback commit log.

## 11. Timeouts, Retries, and Indeterminate EXEC Outcomes

A transaction yields three distinct client observations:

| Client Observation | What Can Be Inferred | What to Do |
| --- | --- | --- |
| `EXEC` returns full array, no errors, conditions met | Group executed on node per Redis semantics | Check invariants and durability needs |
| `EXEC` replies WATCH-aborted | Queued commands in this attempt **did not execute** | Restart from WATCH/GET with fresh data, bounded retries |
| `EXEC` returns array containing runtime errors | Some commands may have succeeded while others failed | Inspect every command; reconcile/repair |
| `EXEC`/connection timeout post-send | Transaction may have executed unbeknownst to client | Mark `UNKNOWN`, inspect operation ID before retrying |
| Auth/config error before protocol | Request could not execute along that path | Fix configuration/secrets, do not blindly retry |

### Dangerous Timeline

```text
T0  Client A: MULTI
T1  Client A: INCR metrics:paid
T2  Client A: EXEC
T3  Redis increments counter from 40 to 41
T4  EXEC response is lost
T5  Client A times out and retries entire MULTI/INCR/EXEC
T6  Redis increments from 41 to 42
```

There was no atomicity bug at the server: the retry logic itself produced **double execution**. If an `operationId` must apply once, the application needs a durable idempotency key/marker persisted within an appropriate boundary alongside reconciliation. A TTL-backed Redis marker helps only within its retention window and while topology retains data; after expiry or replica loss, duplicates can replay.

### Modeling Outcomes for Java Use Cases

An application port can return:

```java
public sealed interface ReservationResult
        permits ReservationResult.Applied,
                ReservationResult.AlreadyApplied,
                ReservationResult.Rejected,
                ReservationResult.Unknown {

    record Applied(String operationId) implements ReservationResult {}
    record AlreadyApplied(String operationId) implements ReservationResult {}
    record Rejected(String reasonCode) implements ReservationResult {}
    record Unknown(String operationId) implements ReservationResult {}
}
```

`Rejected` should strictly represent verified outcomes such as `SOLD_OUT` or `WATCH_CONFLICT` after exhausting retry budgets per contract. `Unknown` preserves uncertainty after timeouts or leader failovers; clients can query by `operationId` rather than submitting a new non-idempotent command.

**Never map every `RedisCommandTimeoutException` to `Rejected`.** Nor should you re-issue `INCR` just because `exec()` returned no reply; which phase failed determines the truth.

## 12. Java and Spring: Separating Redis Transactions from `@Transactional` on Other Stores

In a real system:

```text
POST /orders/{id}/pay
         |
         v
MongoDB: update Order + outbox (authoritative transaction)
         |
         v
Outbox event with operationId/version
         |
         +--------> Redis: cache/rate counter
         +--------> Cassandra: history projection
         +--------> Neo4j: graph projection
```

Even when a Spring service declares `@Transactional`, there is no automatic ACID transaction spanning MongoDB and Redis. Inside Redis, `MULTI/EXEC` governs only Redis commands queued on the **matching connection/slot**. A successful Redis transaction does not guarantee records in Cassandra or Neo4j updated.

A more suitable strategy:

1. **Authoritative source** writes business state and outbox/operation records inside one real transactional boundary.
2. Publishers relay events outward under at-least-once delivery; replays can occur after timeouts.
3. Redis consumers use event IDs/versions to prevent double-incrementing counters or regressing caches. When Redis loses state, recompute/reconcile from the source.
4. Cassandra/Neo4j consumers update independent read models with watermarks, distinguishing stale reads from source failures.
5. APIs demanding immediate strong consistency read from the authoritative source rather than treating Redis caches or counters as accounting ledgers.

Services using Redis as their authoritative store must specify persistence and replication policies rather than assuming `MULTI` provides durability. The stricter the business invariant, the more critical proving behavior on realistic topology becomes.

## 13. Testing: Clarifying PASS, FAIL, and INCONCLUSIVE

A test merely running happy-path `MULTI/EXEC` and asserting `OK` **proves nothing** about conflict handling, runtime errors, or dropped replies. Construct test histories with clear oracles.

| Scenario | How to Reproduce | Expected Observation |
| --- | --- | --- |
| Without MULTI/WATCH | Two Java clients `GET` same integer then `SET` | Lost update can happen |
| Normal MULTI/EXEC | Queue two valid `SET`s and `EXEC` | Replies ordered cleanly; no interleaving during EXEC |
| Queue-time error | Command with bad arity after `MULTI` | `EXEC` aborts group; `QUEUED` replies do not mean commit |
| Runtime error | `INCR` on non-numeric string alongside valid `SET` | `SET` can still apply; no rollback |
| DISCARD before EXEC | `MULTI; SET; DISCARD` | `SET` has no effect |
| WATCH conflict | Two connections WATCH same key, A mutates before B runs EXEC | B aborts; queued commands do not apply |
| WATCH + two keys | One client alters second key during calculation | EXEC aborts; stale snapshot rejected |
| SessionCallback | Use Spring Data Redis on same connection | WATCH genuinely protects read–write sequence |
| Wrong connection | Intentionally split WATCH and EXEC across connections | Test detects unprotected protocol |
| Runtime failure in Lua | `SET` followed by failing command | Write prior to failure persists |
| EXEC response loss | Proxy drops response after request hits Redis | Outcome UNKNOWN; never blindly retry INCR |
| Two-slot Redis Cluster | Transaction touching keys on different slots | Multi-key path rejected or design adjusted |
| Same-hash-tag Redis Cluster | Two same-slot keys used validly | Do not extrapolate to cross-shard durability |
| Replica lag/failover | Kill primary after EXEC ACK | Evaluate new replica state against documented limits |
| Duplicate operation ID | Replay identical request/event | Idempotency preserves single effect within committed scope |
| Expired lease | Worker A holds lock past TTL while Worker B starts | Source fencing/versioning rejects stale worker |

### Concurrent Java Test: Controlled WATCH Conflict

Integration test outline:

```text
Seed key inventory:S-42 = "1"
Connection A: WATCH key
Connection B: WATCH key

Connection A: GET key -> "1"
Connection B: GET key -> "1"

Connection A: MULTI; SET key "0"; EXEC -> successful reply
Connection B: MULTI; SET key "0"; EXEC -> WATCH-abort

Assert:
  only A reports APPLIED
  B returns RETRY_CONFLICT, retries reading "0" and returns SOLD_OUT
  final Redis key = "0"
```

To make the test deterministic, use barriers in the test harness so both A and B complete WATCH/GET before A calls EXEC, instead of relying on thread-scheduler luck. When opening two connections, ensure Redis Cluster/slot rules allow both to target the same key.

### Error Inspection and Observability

A solid fault-injection test records:

- Sanitized `operationId`/tenant/key, transaction attempt number, queued commands, and `EXEC` send timestamp.
- `EXEC` results by index and type, `wasDiscarded`/WATCH-abort flags if exposed by the driver.
- Queue-time errors, runtime errors, `CROSSSLOT`, timeouts, disconnects, and failure phase.
- Topology details (standalone, Sentinel, Cluster), Redis/server/driver versions, replication/persistence settings.
- Source state, marker/idempotency records, and post-recovery side effects.

Classify runs as:

- **PASS:** trace provides sufficient evidence invariants held.
- **FAIL:** verified invariant violation, e.g. two requests both reserve the same seat or retried `INCR` double-increments contrary to contract.
- **INCONCLUSIVE:** server may have executed EXEC, yet logs/operation IDs/readbacks lack evidence to conclude.

Never use mocked Redis to claim concurrent atomicity or failover safety. Single-node Redis tests can verify `WATCH` and non-rollback runtime errors, whereas replication/Cluster behaviors need matching test topologies. Run fault injection strictly on isolated test systems; never kill a primary on shared production clusters.

### Metrics Worth Tracking

`redis_watch_conflicts_total`, `redis_exec_failures_total{kind=queue|runtime|timeout}`, `redis_unknown_write_outcomes_total`, `redis_transaction_latency_seconds`, `redis_retry_attempts_total`, `redis_replica_lag`, and `redis_idempotency_reconciliations_total`. Never attach high-cardinality keys/operation IDs/tenant IDs as metric labels; use access-controlled traces/logs and never log Redis URIs containing credentials.

## 14. Exercise: Holding Reservations in Redis and Finalizing in MongoDB

A Java ticketing platform uses Redis for **short-term holds** and MongoDB as the authoritative booking store. Cassandra retains event history, while Neo4j serves customer–ticket relationship queries. A request payload looks like:

```json
{
  "tenantId": "T-1",
  "seatId": "S-42",
  "expectedVersion": 8,
  "operationId": "reserve-701",
  "customerId": "C-9"
}
```

Redis uses keys:

```text
reservation:{T-1:S-42}:remaining
reservation:{T-1:S-42}:op:reserve-701
```

**Tasks:**

1. Describe an execution schedule where two clients both succeed using `GET remaining` followed by `SET remaining-1`.
2. Design a loop calling `WATCH` on both keys, reading marker/stock, `MULTI`, `DECR` and `SET marker`, `EXEC`; indicate when `UNWATCH` is needed and how to handle `wasDiscarded`.
3. Explain why calling `GET` **inside** `MULTI` cannot supply immediate values for Java conditional checks.
4. Construct a runtime-error `INCR` inside a transaction having `SET` before/after it. Show why `DISCARD` cannot be called to “undo” after `EXEC`.
5. Write a Java Lettuce or `StringRedisTemplate.execute(SessionCallback)` implementation guaranteeing the same connection and inspecting every command reply.
6. Describe what happens if Redis `EXEC` succeeds yet the response is lost. Design operation IDs, markers, and retry/reconciliation policies; state limits on TTL expiry or primary failover.
7. Implement a Lua variant deducting stock when sufficient, comparing round trips, complexity, and runtime-error rollback behavior against `WATCH`.
8. For Redis Cluster, choose hash tags keeping both keys in the same slot without packing an entire tenant into one hot slot.
9. Explain why holding in Redis does not guarantee the final booking in MongoDB, and where to place uniqueness/version/fencing checks so tickets cannot be sold twice.
10. Write tests for concurrent `WATCH`, queue-time errors, runtime errors, `DISCARD`, dropped responses, replication lag, and duplicate outbox events.

**Answer Hints:**

- Two clients can both read `1` and both write `0`; thus `GET` + `SET` is insufficient. `WATCH` monitors decision keys and aborts the transaction if mutated before `EXEC`. After abort, clients must re-read and recompute.
- `MULTI/EXEC` shields commands from other clients interleaving during execution, **not** rolling back already-executed commands on runtime errors. `DISCARD` only flushes queued commands prior to `EXEC`.
- Lettuce needs a dedicated connection for `WATCH/GET/MULTI/EXEC`; Spring Data Redis should use `SessionCallback` or properly configured connection-bound transactions. Inspect null/discard status and every reply rather than treating `QUEUED` as success.
- Timeouts post-`EXEC` yield unknown outcomes; never blindly retry `DECR`. An `operationId` marker helps within its retention window, yet source reconciliation is needed if TTL expires or failover drops state.
- Redis lacks ACID transactions spanning MongoDB, Cassandra, and Neo4j. MongoDB bookings need unique business keys and version/fencing checks to reject stale workers; outboxes deliver idempotent events to read models.
- Integration tests should deterministically synchronize two clients via barriers, verify only one authoritative booking commits, and document Redis persistence/replication limits.

**Key Takeaway:** `MULTI/EXEC` guarantees non-interleaved execution of a command group within supported Redis scope; `WATCH` protects prior reads via optimistic concurrency; `DISCARD` and `UNWATCH` only cancel **queued/watched state before commit**, never undoing already-written data. **Runtime errors and timeouts after `EXEC` can leave mutations behind**, so Java must inspect replies, manage connection lifecycles, and apply operation IDs, idempotency, and reconciliation according to business requirements.
