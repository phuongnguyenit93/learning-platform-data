# Testing Scripts, Transactions, and Per-Command Errors

A Lua call or `EXEC` returning does not mean every business step succeeded. An exception also does not mean Redis left data untouched. To test properly, you must observe individual command results, post-execution state, and application behavior when outcomes are unknown.

This lesson designs test scenarios for Lua, `MULTI/EXEC`, `WATCH`, and pipelines from a Java application. The focus is on failure windows easily hidden by mocks or coarse assertions: queuing errors, runtime type errors, concurrent conflicts, script cache loss, and responses lost after writes.

The Java examples use Java 17, Jedis 5.1, JUnit Jupiter, and Testcontainers 1.19 as API baselines. The Redis version used in examples is explicitly specified; when applying these patterns, use the exact versions and configurations your project must support.

## 1. Start with an Outcome Contract

Before writing tests, distinguish outcomes at the application layer:

| Outcome | Meaning | Example |
|---|---|---|
| Success | Operation met committed conditions | Reserved two units of stock |
| Business rejection | Not executed due to data condition | Insufficient inventory |
| Conflict | Data changed; re-read before retrying if desired | `WATCH` caused `EXEC` to abort |
| Known error | Error reply requiring step-by-step analysis | `WRONGTYPE` inside a transaction |
| Unknown outcome | Insufficient information to conclude | Timeout after sending a mutating script |

If the application API collapses all of these into `false`, callers may retry an operation that already succeeded or ignore an error that needs investigation. Tests should protect that classification.

Even on a known error, you must inspect whether earlier steps mutated state. Redis provides no general rollback for transactions or scripts that hit runtime errors.

## 2. Pipelines, Transactions, and Scripts Need Distinct Assertions

| Mechanism | What to Verify |
|---|---|
| Pipeline | Each reply, which commands ran, and handling when partial results are lost |
| `MULTI`/`EXEC` | Queuing errors, `EXEC` errors, individual replies, and final state |
| `WATCH` + `MULTI`/`EXEC` | Contention ordering, abort behavior, and retries re-reading fresh data |
| Lua | Inputs, business branches, return types, side effects, and mid-script errors |

Pipelining reduces network wait time without creating an atomic command group. A transaction executes its queued commands without other clients interleaving during `EXEC`, yet does not roll back prior writes if one command errors at runtime. Lua executes atomically with respect to other clients while running, yet writes executed before an error are likewise not automatically undone.

Do not apply the same "all or nothing" expectation across all three mechanisms.

## 3. Use Real Redis for Command Semantics

Unit tests can verify the application picked the right script, passed the right keys, and skipped retrying a forbidden error. They cannot replace tests where Redis executes the script or transaction.

Verify at least:

- Scripts run through the exact client and serializers used by the application.
- Keys have the expected data types and initial state.
- Return values decode to Java according to contract.
- Per-command errors are not assumed to roll back the entire group.
- State after errors matches actual side effects.
- Workflows dedicate separate connections for `WATCH`/`MULTI` state.

Each test needs its own namespace or ID. Never run `SCRIPT FLUSH`, `FLUSHDB`, or ACL changes on a shared Redis outside controlled test scope.

## 4. Example Bounded-Range Inventory Reservation Script

Suppose a key is a Redis String holding a non-negative integer up to one million. Requests reserve between 1 and 1,000 units at a time. Outcome contract:

```text
{1, remaining}: reservation succeeded
{0, remaining}: insufficient stock or key missing
error reply: invalid arguments or state
```

Script:

```lua
local quantity = tonumber(ARGV[1])
if quantity == nil
    or quantity < 1
    or quantity > 1000
    or quantity ~= math.floor(quantity) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', KEYS[1])
if raw == false then
    return {0, 0}
end

local stock = tonumber(raw)
if stock == nil
    or stock < 0
    or stock > 1000000
    or stock ~= math.floor(stock) then
    return redis.error_reply('INVALID_STOCK')
end

if stock < quantity then
    return {0, stock}
end

local remaining = redis.call(
    'DECRBY', KEYS[1], string.format('%.0f', quantity))
return {1, remaining}
```

Keeping numbers small avoids relying on Lua numbers across large integer domains where precision requires separate care. Key writers must store integers in a representation accepted by Redis `DECRBY`; `tonumber` parsing a string does not prove every numeric format is valid for that command.

The example only handles inventory reservation inside Redis. It has no deduplicating operation ID and does not coordinate atomically with an external order database. Sending the same request twice can decrement stock twice if enough stock remains.

## 5. Data Matrix for the Script

| Initial State | Quantity | Expected Result | Final State |
|---|---|---|---|
| Stock 5 | 2 | `{1, 3}` | Stock 3 |
| Stock 2 | 2 | `{1, 0}` | Stock 0 |
| Stock 1 | 2 | `{0, 1}` | Unchanged |
| Key missing | 2 | `{0, 0}` | Key not created |
| Stock 5 | 0 | `INVALID_QUANTITY` | Unchanged |
| Stock 5 | Negative or fractional | `INVALID_QUANTITY` | Unchanged |
| Stock 5 | Non-numeric string | `INVALID_QUANTITY` | Unchanged |
| Stock holds text | 2 | `INVALID_STOCK` | Unchanged |
| Key is a Hash | 2 | `WRONGTYPE` on `GET` | Hash type unchanged |
| Stock has valid TTL | 2 | Succeeds if sufficient | TTL preserved per `DECRBY` semantics |

Include both boundary values and out-of-range inputs. Testing only stock 5, quantity 2 misses shortages, corrupt data, and argument serializer bugs.

If `quantity` is serialized as a quoted JSON String instead of the expected numeric string, the script can reject it. Testing through the real Spring or client path exposes such bugs.

## 6. Java Test Example Against a Real Server

The code below uses a dedicated Redis container for the test class. JUnit, Testcontainers, and Jedis dependencies should be declared per your project's version management.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Response;
import redis.clients.jedis.Transaction;
import redis.clients.jedis.exceptions.JedisDataException;

@Testcontainers
class RedisOperationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    private Jedis connect() {
        return new Jedis(REDIS.getHost(), REDIS.getMappedPort(6379));
    }

    @Test
    void runtimeErrorDoesNotRollbackOtherTransactionCommands() {
        String typeKey = "test:tx:type:" + UUID.randomUUID();
        String markerKey = "test:tx:marker:" + UUID.randomUUID();

        try (Jedis jedis = connect()) {
            try {
                jedis.set(typeKey, "plain-text");

                Transaction transaction = jedis.multi();
                Response<Long> wrongType = transaction.hset(
                        typeKey, "field", "value");
                Response<String> marker = transaction.set(
                        markerKey, "completed");

                List<Object> replies = transaction.exec();

                assertEquals(2, replies.size());
                assertThrows(JedisDataException.class, wrongType::get);
                assertEquals("OK", marker.get());
                assertEquals("plain-text", jedis.get(typeKey));
                assertEquals("completed", jedis.get(markerKey));
            } finally {
                jedis.del(typeKey, markerKey);
            }
        }
    }
}
```

The test does not stop at `JedisDataException`. It proves the other `SET` command ran and the Hash write did not mutate the original String. The failed command's error reply is inspected via its corresponding `Response`, rather than being collapsed into an assumption that the transaction rolled back.

How libraries surface errors can differ across APIs or versions. When switching clients, tests must inspect each command's actual outcome and maintain identical assertions on Redis state rather than just swapping exception names.

To test the inventory reservation script, store the Lua text in a `RESERVE_SCRIPT` text block inside the test class and add a test following the same connection pattern:

```java
String stockKey = "test:stock:" + UUID.randomUUID();
try (Jedis jedis = connect()) {
    try {
        jedis.set(stockKey, "5");

        Object reply = jedis.eval(
                RESERVE_SCRIPT,
                List.of(stockKey),
                List.of("2"));

        assertEquals(List.of(1L, 3L), reply);
        assertEquals("3", jedis.get(stockKey));

        assertThrows(JedisDataException.class, () -> jedis.eval(
                RESERVE_SCRIPT,
                List.of(stockKey),
                List.of("0")));

        assertEquals("3", jedis.get(stockKey));
    } finally {
        jedis.del(stockKey);
    }
}
```

`RESERVE_SCRIPT` is the real script shown earlier, not a mock. Lua integer returns are asserted according to Jedis's reply types in this baseline example. If the application uses another serializer or framework, add tests exercising that exact path.

## 7. Queue-Time Errors Differ from Runtime Errors During EXEC

A syntax or arity error can occur before the transaction executes:

```redis
MULTI
SET test:queue:missing-value
SET test:queue:marker completed
EXEC
```

The first `SET` lacks a value. This is a raw protocol example to trigger a queue-time error, rather than standard Java client syntax. Redis records the transaction error and `EXEC` can return `EXECABORT`; queued commands are not applied as in a valid transaction.

Tests must verify:

- The error occurred during the queuing stage.
- `EXEC` is not interpreted as a success.
- The marker was not created by that transaction.
- The connection is not left stuck in an unexpected transaction state.

By contrast, `HSET` on a String has valid syntax, so it queues cleanly and only fails at execution time. In that case, other commands in `EXEC` still execute, as demonstrated in the Java test above.

Never use a single shared `catch` branch to conclude that both cases "left everything unchanged".

## 8. WATCH Must Be Tested with Two Coordinated Connections

A `WATCH` test must deliberately place contention inside the right window:

```text
A: WATCH stockKey
A: GET stockKey -> reads 5
B: SET stockKey 4
A: MULTI
A: SET stockKey 3
A: EXEC -> aborted because key changed
```

Key assertions:

1. `EXEC` aborts per the client's result type; in the corresponding Jedis API this is typically `null`.
2. Value remains `4` from B, not `3` from A.
3. The retry branch re-reads `4` instead of reusing `5`.
4. Retry count or deadline is bounded.

Use two distinct connections. One shared connection does not model two independent competing workflows and can even intermix `WATCH`/`MULTI` state.

Across multiple threads, coordinate with latches or barriers. Never rely on `Thread.sleep(10)` hoping B always writes between `GET` and `EXEC`.

Also verify that aborting before `MULTI` clears watches (`UNWATCH`) and aborting after `MULTI` issues `DISCARD` per protocol. Connections returned to a pool must be clean for the next borrower. If state or connection health is uncertain, invalidate/evict the resource using the client's mechanism rather than returning it as clean.

## 9. Checking Per-Command Errors in Pipelines

A pipeline might contain:

```text
SET A text
HSET A field value       -> wrong type
SET B completed
```

There is no batch-wide rollback guarantee. Tests should verify A remains a String, the `HSET` error is observed, and B may have been written.

With APIs using placeholders such as `Response`, do not just call `sync()` and ignore individual responses. An error might only surface when reading the specific command's result depending on client behavior.

If an application wrapper returns an aggregated result, preserve the correlation:

```text
commandId -> succeeded / explicit error / unknown outcome
```

A single `batchSucceeded` flag is insufficient to decide whether to retry non-idempotent writes. Losing a reply mid-pipeline differs from receiving an explicit `WRONGTYPE` error reply.

## 10. Scripts That Fail After Writing Do Not Roll Back

An intentionally flawed script to verify understanding of semantics:

```lua
redis.call('INCR', KEYS[1])
return redis.call('HSET', KEYS[1], 'field', 'value')
```

If the key did not exist, `INCR` creates a String `"1"`, and then `HSET` fails with `WRONGTYPE`. After the error, the key still holds `"1"`. This script is a fault-demonstration fixture in a test environment, not a business implementation to use.

Tests must verify both the error reply and the remaining `"1"` value. Asserting only that `eval` threw an exception allows wrapper changes to continue hiding partial side effects.

Lessons for real scripts:

- Validate arguments before mutating state.
- Validate data types and business preconditions at the right time.
- Order operations to minimize failure likelihood after writes.
- Never assume all runtime errors are caught before the first step.
- Design recovery if partial mutations can still happen.

Even `redis.pcall` does not turn a script into a rollback-capable transaction. It allows the script to catch a command error and proceed per its logic; any earlier mutations still need explicit handling.

## 11. Verifying Atomicity via Invariants Rather Than a Single Run

For the inventory reservation script, set stock to 100 and dispatch 160 requests reserving one unit each, with each task using a valid connection per the client's model.

If all calls complete with explicit outcomes and no out-of-design retries, expected invariants are:

```text
100 requests succeed
60 requests are rejected for insufficient stock
final stock equals 0
no negative stock
```

Tests should count success replies, rejection replies, and technical errors separately. Never lump all exceptions into "insufficient stock", or connection errors could make the test appear to pass.

Avoid deadlocking the test itself: if an executor has only 8 threads, never make 160 tasks wait on a barrier demanding all 160 arrive before proceeding. Use a starting gate opened by the coordinator thread after submitting tasks, then collect each result with a deadline.

This verifies an invariant within a single Redis and a single implementation. It does not prove atomicity across multiple shards or with an external database.

## 12. TTL and Data Versioning Belong in Assertions

A script change might preserve the stock count while accidentally dropping TTL if it switches to a write command with different semantics.

If the contract requires preserving expiration:

1. Create the key with initial data and a TTL long enough for the test.
2. Read remaining TTL as pre-operation evidence.
3. Execute the script.
4. Verify the value is right and TTL remains within reasonable bounds.
5. Do not demand exact `PTTL` equality between before and after because time elapsed.

If the contract requires extending TTL, verify the extension within an allowed window. These are two distinct goals; never use a single "positive TTL" assertion to conclude both are right.

For deduplicating operation-ID markers, the marker's TTL is also part of the contract. Tests must confirm repeated calls within the window do not apply side effects twice, and state clearly what happens once the marker expires. Never test with a short TTL and extrapolate that long-lived replays are also deduplicated.

## 13. EVALSHA, NOSCRIPT, and Script Caching

A script-cache test suite should include:

```text
SCRIPT LOAD -> receive SHA
EVALSHA SHA -> succeeds
flush script cache in an owned test server
EVALSHA SHA -> NOSCRIPT
wrapper fallback -> runs exact script and returns result
```

Only flush the script cache on a test Redis fully controlled by the suite. It affects server-wide state, not just a single test key.

Fallback should apply strictly to `NOSCRIPT` per contract. If a wrapper catches timeouts as well and re-runs `EVAL` on a mutating script that may already have run, it can apply side effects twice.

In Cluster, script caches are per-node. A test loading a script on one node does not prove other nodes or nodes that just received migrated slots have it. Test routing and fallback across the topology if the application relies on it.

If `EVALSHA` is part of a pipeline, other commands may already have executed even if one element returned `NOSCRIPT`. Tests must ensure wrappers do not replay the entire pipeline of non-idempotent writes just to recover from a missing script.

## 14. Timeouts Are Neither Cancellation Nor Rollback Signals

A timeline to test:

```text
Java sends write request
Redis executes successfully
Response is lost
Java times out
Application decides whether to retry
```

Client timeouts neither abort an already-executing script nor roll back `EXEC`. Tests may require a proxy or connection-control mechanism to hit the exact window, plus independent server-state evidence before and after.

Do not randomly stop a container and claim you accurately tested "lost response after commit". Depending on timing, the command might not have arrived, might be mid-execution, or might have finished.

If the operation carries an operation ID, verify two calls with the same ID produce one business side effect per design. Without such a mechanism, tests should expose the duplicate-write risk and the API must preserve an unknown outcome instead of claiming it definitely did not execute.

Tools for killing scripts or connections also have their own constraints. Never design tests around an assumption that closing a socket or hitting a Java timeout will undo a mutating script.

## 15. ACLs, Cluster, and Environmental Conditions

An unauthenticated standalone Redis can run every example without testing real permissions.

When ACLs are required, test execution permission for the script/transaction as well as every subcommand used inside. Never treat permission to call an outer API as proof that all internal operations are permitted. Also verify state after permission errors instead of assuming a permission error acts like a full rollback.

For Cluster:

- Keys of a multi-key script or transaction must satisfy same-slot requirements per operation.
- Hash tags keep related keys in the same slot but also concentrate load.
- Redirects or slot migrations can affect connections and script caches.
- Multi-node pipelines, where supported by a client, do not create a global transaction.

Tests should cover both valid same-slot key placement and violations to verify the application classifies `CROSSSLOT` or topology errors properly. Never mask key-model flaws with infinite retries.

Persistence, replication, and failover are separate dimensions. Passing script tests does not prove recent writes survive every server failure; that requires dedicated configurations and tests aligned with data guarantees.

## 16. Preserve Enough Evidence to Investigate Failures

A failing test should report:

| Evidence | Purpose |
|---|---|
| Server/client versions and relevant config | Distinguish environment drift from logic changes |
| Test name and test operation ID | Correlate steps of the same run |
| Non-sensitive test keys | Inspect exact state without mixing other tests' data |
| Failure stage | Queue, `EXEC`, script, decoding, or awaiting reply |
| Per-command replies | Distinguish partial errors from group outcomes |
| Post-operation Redis state | Prove actual side effects |
| Attempt count and wait duration | Spot unintended retries or hung tests |

Do not assert verbatim exception messages if wording changes do not affect the contract. You can check error types or meaningful codes while prioritizing assertions on state and business outcomes.

Conversely, never drop error assertions just because final state looks right. A wrapper might be swallowing errors and returning false success, misleading callers in other scenarios.

## 17. Pre-Deployment Verification Matrix

A minimal scenario set can include:

1. Lua success, unmet business condition, and out-of-range inputs.
2. Missing keys, wrong types, or invalid stored data.
3. Scripts failing before writes and fixture scripts failing after a write.
4. Transactions failing at queue time and failing at execution time.
5. One transaction command failing while another succeeds.
6. `WATCH` conflicts, re-reading retries, and retry limits.
7. `DISCARD`/`UNWATCH` and connection reusability along error paths.
8. Pipelines with one failing response and other succeeding responses.
9. `EVALSHA` hitting `NOSCRIPT` and falling back within proper scope.
10. TTL preservation or extension per contract.
11. Concurrent invocations preserving data invariants.
12. Timeouts or lost responses not being interpreted as "definitely not written".
13. Operation IDs preventing duplicate application within the committed window.
14. Multi-slot keys, ACLs, and topology tested for supported environments.

Good script and transaction tests always pair replies with post-execution state. By separating stage-specific errors and preserving unknown outcomes, Java applications can decide whether to retry, reject, reconcile, or recover using evidence instead of reacting to a generic exception.