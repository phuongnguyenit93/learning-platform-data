# Testing Concurrent Updates and Idempotency

## 1. No Lost Updates and No Duplicate Effects on Retries Are Two Contracts

A counter is updated by 100 workers. Another request times out and gets retried three times. If tests only check "no exceptions thrown", the system can still both lose valid updates and execute a business action multiple times.

You must distinguish:

- **Concurrency update safety:** valid overlapping requests do not lose changes or break invariants.
- **Idempotency:** re-executing the same operation under its defined identifier and contract produces no additional business side effects beyond the first application.
- **Delivery reliability:** does the client know whether a request arrived and executed?

`INCR` prevents an increment from being lost to a client-side read–modify–write sequence. However, sending `INCR` twice still increments twice. Conversely, repeating `SET` with the same value keeps the final contents identical, yet `SET` with a relative TTL can shift the deadline on each retry. Idempotency must be defined across all effects the application cares about.

This lesson covers how to write invariants, create controlled contention, test duplicate requests, and recognize the limits of Redis test evidence.

## 2. Start with Testable Invariants

An invariant is a property that must hold regardless of which valid interleaving order requests execute in.

| Problem | Primary Invariant | Supporting Evidence |
|---|---|---|
| Counter summing valid deltas | Final total equals initial total plus every accepted delta once | Each individual reply fits a valid execution history |
| Inventory reservation | Never oversell and never go negative | Remaining quantity plus reserved quantity equals initial stock |
| Revisioned update | Stale versions never overwrite an already-accepted newer version | Conflict/CAS rejection statuses are accurate |
| Retried message handling | One event ID produces no extra side effects | Replays return status/result per contract |
| Misused idempotency key | Same key with different payload is rejected or handled per explicit policy | Second payload is never silently applied |

Do not check only the final sum if individual responses return wrong values that mislead callers. For example, two callers both told "reservation succeeded" while stock was decremented only once still violates the contract.

Also, never force thread 1 to win. For overlapping requests, multiple serial orders can be valid; assertions must focus on invariants and any happens-before relationships required by the contract.

## 3. Reproducing Lost Updates with Interleaved Schedules

A bug-prone Java implementation:

```java
long before = Long.parseLong(commands.get(counterKey));
commands.set(counterKey, Long.toString(before + 1));
```

Starting from 0:

| Step | Worker A | Worker B | Redis Value |
|---|---|---|---|
| 1 | `GET` → 0 | | 0 |
| 2 | | `GET` → 0 | 0 |
| 3 | `SET 1` | | 1 |
| 4 | | `SET 1` | 1 |

Two increments were requested, yet the total only increased by one. Redis executed each command properly; the application's command sequence was not atomic.

Use an appropriate server-side increment:

```java
Long after = commands.incr(counterKey);
```

`INCR` operates on integers stored as Redis Strings; it does not understand arbitrary JSON objects or serialized Java objects. Semantics and integer bounds are documented at [Redis INCR](https://redis.io/docs/latest/commands/incr/).

If you need "check sufficient stock then subtract", a bare `DECRBY` does not enforce a non-negative guard. You must perform the check and update within the same atomic scope and test the corresponding inventory invariant.

To demonstrate a read–modify–write race deterministically, place a barrier **after both workers have read** and before writing in a test implementation. A barrier at the very start of the request only starts workers near the same time; it does not force both to read the same initial value.

## 4. The Concurrency Harness Itself Must Be Correct

A test that submits 20 futures and reads the total immediately can fail simply because it did not wait for completion, not because Redis lost an update. A test that submits tasks without reading their results can silently miss exceptions inside tasks.

A harness must:

1. Prepare state before opening the gate to tasks.
2. Bring tasks to a coordinated starting point.
3. Wait for all results with a finite deadline.
4. Propagate worker exceptions back to the test thread.
5. Read the final state after tasks have finished.
6. Shut down the executor so tasks cannot leak into teardown or subsequent tests.

`CountDownLatch` works well for a one-shot starting gate; `CyclicBarrier` can fit repeated rendezvous points. Never use `Thread.sleep(10)` as a promise that all threads are ready. See [Java 17 CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

Do not submit more tasks waiting at a barrier than the pool has threads able to reach it, while requiring every task to report ready before opening the gate. For instance, a 4-thread pool with 20 tasks needing all 20 to hit `ready` will deadlock after the first 4. Match the worker model or batch size accordingly.

`Future.get(timeout, unit)` both retrieves results and surfaces task failures; do not treat `isDone()` as proof that a task succeeded. API details are in [Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html).

## 5. An Idempotency Contract Needs Scope and Payload Binding

An example request contract:

```text
Scope: a specific counter/aggregate
requestId: business request identifier, preserved across retries
payload: positive delta for that request

Unseen requestId -> apply delta, save result
Seen requestId + same delta -> return original result, do not add again
Seen requestId + different delta -> CONFLICT, do not add again
```

Identical payloads do not imply identical business operations. Two customers buying the same item with quantity 1 are two distinct requests if their request IDs differ. Conversely, retries of the same business operation must retain the same request ID rather than generating a new UUID after every timeout.

For multi-field payloads, define a canonical representation or fingerprint tied to business semantics. Changing JSON field ordering should not accidentally create a different request if the contract deems them equal payloads. You must also decide whether tenant, resource, operation, schema version, and value units belong in the comparison scope.

Never accept an arbitrary global client-supplied request ID while ignoring identity/tenant scope. Tests should prove two valid scopes do not collide on each other's deduplication records.

## 6. Why a Single SET NX Marker Is Often Insufficient

A pattern that easily misses steps:

```text
SET request:r-42 processing NX PX ...
    ↓
execute business side effect
    ↓
write done
```

Windows to test:

- Crash after setting the marker but before the side effect: retries may be blocked even though nothing executed.
- Side effect succeeds but crash happens before `done`: retries cannot tell whether it succeeded.
- Lease expires while old worker is still running: a new worker can execute concurrently.
- Marker gets evicted or lost on failover: the system forgets the request was already processed.

A useful marker belongs inside a proper state/ownership protocol with matching result tracking and reconciliation. Never turn a `SET NX` reply into an exactly-once promise for a payment API or an external database transaction.

In the example below, both the side effect and the request ledger live inside **the same Redis Hash**, allowing verification over a small atomic boundary. This is an intentionally scoped learning model, not a universal solution for external side effects.

## 7. Example: Idempotent Counter Inside a Single Hash

A fixture key:

```text
it:{batch-7}:counter
```

Stored fields:

```text
field total          -> "7"
field request:r-42   -> "7:7"
```

The value `7:7` means the payload delta was 7 and the total immediately after applying that request was 7. If later requests raise the total to 20, replaying `r-42` still returns the original result `7` per contract; it does not pretend to be a fresh update at total `20`.

The model restricts deltas and totals to a small numeric range so Lua arithmetic never depends on integers exceeding double precision. This example omits per-request-field TTLs; retention is discussed separately so the possibility of forgetting deduplication history is not hidden.

The script performs all checks first, then uses a final `HSET` to write both the new total and the request record. `HSET` supports multiple field/value pairs; see [Redis HSET](https://redis.io/docs/latest/commands/hset/).

## 8. Java Adapter and Illustrative Script

The example uses Java 17 and Lettuce. Client dependencies must match the Redis version under test; keep the same UTF-8 String codec on both read and write paths.

File `IdempotentCounter.java`:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Objects;

public final class IdempotentCounter {
    public enum Status { APPLIED, REPLAY, CONFLICT }
    public record Result(Status status, long totalAfterOriginal) {}

    private static final String SCRIPT = """
        local requestId = ARGV[1]
        local deltaText = ARGV[2]
        if not requestId or #requestId == 0 or #requestId > 64
           or not string.match(requestId, '^[%w_-]+$') then
            return redis.error_reply('INVALID_REQUEST_ID')
        end
        if not deltaText or not string.match(deltaText, '^[1-9]%d*$') then
            return redis.error_reply('INVALID_DELTA')
        end
        local delta = tonumber(deltaText)
        if not delta or delta > 1000000 then
            return redis.error_reply('DELTA_OUT_OF_RANGE')
        end

        local field = 'request:' .. requestId
        local saved = redis.call('HGET', KEYS[1], field)
        if saved then
            local savedDelta, savedTotal = string.match(saved, '^(%d+):(%d+)$')
            if not savedDelta then
                return redis.error_reply('CORRUPT_REQUEST_RECORD')
            end
            if savedDelta ~= deltaText then
                return {'CONFLICT', savedTotal}
            end
            return {'REPLAY', savedTotal}
        end

        local currentText = redis.call('HGET', KEYS[1], 'total') or '0'
        local current = tonumber(currentText)
        if not current or current < 0 or current > 1000000000
           or current ~= math.floor(current) then
            return redis.error_reply('INVALID_COUNTER_STATE')
        end
        local next = current + delta
        if next > 1000000000 then
            return redis.error_reply('TOTAL_OUT_OF_RANGE')
        end
        local nextText = string.format('%.0f', next)
        redis.call('HSET', KEYS[1],
            'total', nextText,
            field, deltaText .. ':' .. nextText)
        return {'APPLIED', nextText}
        """;

    private final RedisCommands<String, String> commands;
    private final String key;

    public IdempotentCounter(RedisCommands<String, String> commands, String key) {
        this.commands = Objects.requireNonNull(commands);
        this.key = Objects.requireNonNull(key);
    }

    public Result add(String requestId, long delta) {
        List<Object> reply = commands.eval(
            SCRIPT, ScriptOutputType.MULTI,
            new String[] { key }, requestId, Long.toString(delta)
        );
        if (reply == null || reply.size() != 2) {
            throw new IllegalStateException("Unexpected script reply");
        }
        return new Result(
            Status.valueOf((String) reply.get(0)),
            Long.parseLong((String) reply.get(1))
        );
    }
}
```

Meaningful outcomes:

| Status | Effect | `totalAfterOriginal` |
|---|---|---|
| `APPLIED` | Applied the new request's delta | Total right after that application |
| `REPLAY` | No additional change | Stored result for the original request |
| `CONFLICT` | Rejected differing payload with same ID | Original result for illustrative reconciliation |

In production, a conflict response might withhold the original result if data policy forbids exposing it; the example assumes the caller is authorized for that aggregate.

Short scripts execute atomically in the sense that no other client commands interleave, yet Lua does not provide general rollback of writes performed before a later error. The example consolidates mutations into the final `HSET` with no subsequent writes; resource failures, unknown outcomes, and system data loss still require consideration. Scripting principles are documented at [Redis Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Do not allow any other write path to directly edit `total` or delete request fields outside the protocol. Tests prove the contract only while those data-ownership assumptions hold.

## 9. Real Redis Fixture for the Tests

The test suite uses JUnit Jupiter, Testcontainers, and Lettuce. Examples can use Testcontainers 2.x with `org.testcontainers:testcontainers` and `org.testcontainers:testcontainers-junit-jupiter` alongside your project's BOM, JUnit Jupiter, and client dependencies.

The following fixture and subsequent tests live in the same class. Parallel execution of test methods is disabled as shown below; concurrent tasks within each test are explicitly driven by the harness.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class IdempotentCounterIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    ).withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;
    private IdempotentCounter counter;
    private String key;

    @BeforeEach
    void setUp() {
        client = RedisClient.create(RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build());
        connection = client.connect();
        commands = connection.sync();
        key = "it:{" + UUID.randomUUID() + "}:counter";
        counter = new IdempotentCounter(commands, key);
    }

    @AfterEach
    void tearDown() {
        try {
            if (connection != null) {
                connection.close();
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }

    // Add the helper and @Test methods from the following sections here.
}
```

The image is pinned for the illustrative fixture; choose an image matching your project's version contract. The container allocates a dynamic host port, each test uses a unique UUID key, no `FLUSHDB` is needed, and tests do not rely on execution order.

Do not assume the host port is 6379 or the host is localhost. Retrieve mappings after the container has started; lifecycles and dynamic addresses are explained in [Testcontainers quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/).

## 10. Bounded Concurrent Launch Helper

Add the helper to the test class:

```java
private static <T> List<T> runTogether(List<Callable<T>> tasks) throws Exception {
    if (tasks.isEmpty() || tasks.size() > 32) {
        throw new IllegalArgumentException("Use a bounded group of 1..32 tasks");
    }
    ExecutorService executor = Executors.newFixedThreadPool(tasks.size());
    CountDownLatch ready = new CountDownLatch(tasks.size());
    CountDownLatch start = new CountDownLatch(1);
    List<Future<T>> futures = new ArrayList<>();

    try {
        for (Callable<T> task : tasks) {
            futures.add(executor.submit(() -> {
                ready.countDown();
                if (!start.await(10, TimeUnit.SECONDS)) {
                    throw new TimeoutException("Start gate timed out");
                }
                return task.call();
            }));
        }
        assertTrue(ready.await(10, TimeUnit.SECONDS), "Workers not ready");
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        start.countDown();

        List<T> results = new ArrayList<>();
        for (Future<T> future : futures) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Concurrent operation deadline exceeded");
            }
            results.add(future.get(remaining, TimeUnit.NANOSECONDS));
        }
        return results;
    } finally {
        start.countDown();
        for (Future<T> future : futures) {
            if (!future.isDone()) {
                future.cancel(true);
            }
        }
        executor.shutdownNow();
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Test workers did not terminate");
        }
    }
}
```

This is a helper for a small task group in the lesson, not a load generator. Tasks share the same adapter/Lettuce connection for regular commands; if tests need multiple connections or multiple JVMs, design the fixture accordingly.

A single shared deadline after opening the gate avoids granting each future an extra 10 seconds that scales total wait time with task count. When the helper fails, preserve logs/causes and clean up thoroughly so tasks cannot bleed into subsequent tests.

Client resources and command timeouts must still be finite. `future.cancel(true)` does not prove an already-sent Redis command was rolled back; it only attempts to interrupt the task at the Java layer.

## 11. Test That Distinct Requests Lose No Updates

```java
@Test
void distinctRequestsPreserveEveryAcceptedDelta() throws Exception {
    List<Callable<IdempotentCounter.Result>> tasks = new ArrayList<>();
    for (int i = 0; i < 16; i++) {
        String requestId = "r-" + i;
        tasks.add(() -> counter.add(requestId, 2));
    }

    List<IdempotentCounter.Result> results = runTogether(tasks);

    assertEquals("32", commands.hget(key, "total"));
    assertTrue(results.stream().allMatch(r ->
        r.status() == IdempotentCounter.Status.APPLIED));

    Set<Long> actualTotals = new HashSet<>();
    results.forEach(r -> actualTotals.add(r.totalAfterOriginal()));
    Set<Long> expectedTotals = new HashSet<>();
    for (long i = 1; i <= 16; i++) {
        expectedTotals.add(2 * i);
    }
    assertEquals(expectedTotals, actualTotals);
}
```

Do not require `r-0` to receive total `2`. Execution order can differ from submission order. Checking both the final total and the set of valid intermediate totals can catch both lost updates and responses mismatched with actual mutations.

A counter variant using only `INCRBY` should likewise verify both the sum of deltas and returned totals if the contract returns the post-increment value. When requests can be rejected, the expected total must reflect only accepted requests per the model, not blindly sum every submitted request regardless of outcome.

## 12. Test That Concurrent Copies Apply Once

```java
@Test
void concurrentCopiesApplyOnlyOneEffectAndReplayOneResult() throws Exception {
    List<Callable<IdempotentCounter.Result>> tasks = new ArrayList<>();
    for (int i = 0; i < 16; i++) {
        tasks.add(() -> counter.add("same-request", 7));
    }

    List<IdempotentCounter.Result> results = runTogether(tasks);

    assertEquals("7", commands.hget(key, "total"));
    assertEquals(1L, results.stream().filter(r ->
        r.status() == IdempotentCounter.Status.APPLIED).count());
    assertEquals(15L, results.stream().filter(r ->
        r.status() == IdempotentCounter.Status.REPLAY).count());
    assertTrue(results.stream().allMatch(r -> r.totalAfterOriginal() == 7));
}
```

This is the adapter's contract when there are no operational failures and all copies complete. Another system might return `IN_PROGRESS` for duplicates instead of waiting/replaying immediately; its tests must reflect its actual contract rather than mechanically copying the `APPLIED`/`REPLAY` counts here.

Checking only `total == 7` could let an implementation slip through that applies once yet returns "freshly APPLIED" 16 times. Therefore, check both status counts and the values returned to callers.

## 13. Test Misused IDs and Payloads

```java
@Test
void sameIdWithDifferentPayloadIsAConflict() {
    IdempotentCounter.Result first = counter.add("r-42", 3);
    IdempotentCounter.Result conflict = counter.add("r-42", 4);

    assertEquals(IdempotentCounter.Status.APPLIED, first.status());
    assertEquals(IdempotentCounter.Status.CONFLICT, conflict.status());
    assertEquals("3", commands.hget(key, "total"));
    assertEquals(3, conflict.totalAfterOriginal());
}

@Test
void equalPayloadWithDifferentIdsRepresentsTwoRequests() {
    counter.add("order-a", 7);
    counter.add("order-b", 7);

    assertEquals("14", commands.hget(key, "total"));
}
```

Add a concurrent variant where two different payloads with the same ID race. One payload is applied and the other conflicts; which payload wins must not be asserted based on thread number. The final total must equal the `APPLIED` delta and not the sum of both deltas.

In systems with multiple aggregates or tenants, add a test using the same request ID across two valid scopes. If the identity contract is `(tenant, aggregate, requestId)`, those two scopes must not mistakenly share deduplication records. If the contract is intentionally global, test the global rule accordingly.

## 14. Simulating a Caller Losing a Result Without Reapplying

An application-protocol-level test:

```java
@Test
void retryAfterDiscardingTheFirstResponseKeepsTheOriginalEffect() {
    counter.add("r-lost-response", 5); // Intentionally discard the first response.
    counter.add("another-request", 2);

    IdempotentCounter.Result retry = counter.add("r-lost-response", 5);

    assertEquals(IdempotentCounter.Status.REPLAY, retry.status());
    assertEquals(5, retry.totalAfterOriginal());
    assertEquals("7", commands.hget(key, "total"));
}
```

This test proves that when a caller resends the same ID after a previous application, the total does not increase again and the original result is not overwritten by the current total. It **does not** inject real network packet loss or test all Lettuce reconnect settings.

To test the transport layer, add fault injection at meaningful boundaries: did the request reach the server, was the side effect written, and did the response reach the caller? Dropping the network before any send only tests the unreachable path, not the "written but response lost" window.

Lettuce has configurable replay/buffering behavior on reconnect; retries can originate in both the client and business code. Do not treat a timeout as proof that the command never ran. Bounds are detailed in [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

If scripts are invoked by SHA in production code, test the uncached/`NOSCRIPT` path through the corresponding adapter. Reloading the script must never issue a fresh request ID for the same business operation.

## 15. Recording Per-Operation Traces for Stronger History Checks

A correct final total can mask transient errors or bad responses. When stronger verification is needed, record an operation history in the harness:

```text
operationId
requestId and canonical payload
start timestamp from the harness monotonic clock
completion timestamp
result or error/unknown classification
```

**Linearizability** requires each operation to appear to take effect at a single point between its invocation and return, while respecting real-time order: if A returned before B started, any valid explanatory history must place A before B. Overlapping operations may be ordered in any valid sequence.

Do not sort by submission time or thread number and compare responses against one arbitrary order. A checker must find at least one sequential history consistent with the model and timing constraints; if none exists, the test has proof of a violation.

For timed-out operations, do not assume they did not execute when building the model. Mark them unknown and reconcile state, or include both possibilities in the checker's allowed transitions per contract.

A latched test group exercises only a subset of possible concurrent schedules. Running additional seeded randomized schedules expands coverage, though passing runs still do not constitute a mathematical proof for every schedule and infrastructure fault.

## 16. Testing WATCH/MULTI/EXEC Differs from Testing Scripts

If the implementation uses optimistic locking:

1. Watch keys using `WATCH` on a connection dedicated to that request.
2. Read state and compute changes.
3. `MULTI`/queue/`EXEC`.
4. On conflict, retry within a configured attempt budget and deadline.

Tests must verify conflict detection, bounded retries, and final invariants. Do not share a single connection holding transaction state across threads, which unintentionally serializes or mixes transactions and invalidates the test.

`MULTI` alone does not make an earlier read a CAS condition; `WATCH` or alternative logic is required. Redis transactions also do not provide general rollback on runtime errors within an `EXEC` command. See [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

With Cluster, multi-key scripts/transactions must satisfy hash-slot constraints. A standalone fixture will not catch `CROSSSLOT` errors. Test against a real topology for Cluster contracts; see [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

## 17. Retention and Loss of Deduplication History Are Part of the Contract

The Hash example in this lesson keeps all request records and the total together. This makes the relationship easy to test, but history grows with request count; never use a single unbounded global Hash for all business traffic.

In real deployments, choose aggregate lifecycles, data partitioning, and retention policies. Questions that need tests:

| Event | What Must Be Defined |
|---|---|
| Deduplication record expires | Will an old request be executed again? |
| Key is evicted | Can the system still prove the request was processed? |
| Restored from an older snapshot | Which results or request records may be missing? |
| Failover drops the latest writes | Where could retries cause duplicate effects? |
| Request records pruned while total remains | Can the same request be added again and corrupt the total? |
| Whole aggregate cleaned up | Which source determines the aggregate is closed and replays are disallowed? |

A 24-hour deduplication TTL is a **window** conditional on data remaining present, not eternal idempotency. Switching from "TTL from first write" to "extended on each replay" changes both retention duration and memory usage; tests must verify the chosen policy.

If requests can be replayed far later, use a durable idempotency store matching that window or a rule rejecting overly stale requests. Raising TTLs indefinitely without capacity sizing merely shifts the risk to memory exhaustion.

## 18. External Side Effects Need Dedicated Verification

A Redis script cannot be atomic with a sent email, a payment API call, or an independent JDBC transaction. These scenarios must be tested with the real application mechanisms:

```text
write idempotency record -> crash before external side effect
external side effect created -> crash before recording result
external result recorded -> response lost
old worker continues after lease/authority expired
```

If the target supports an idempotency key, propagate the same key to the target and verify actual side-effect counts there. When using an authoritative database, you may need unique constraints, outbox tables, or status ledgers inside the same transaction. A mock returning success twice does not prove the external system saw only one effect.

For Streams workers, redelivery and reclaim can send the same business item to another consumer. `XACK` after a successful side effect still has a crash window; verify that the event/request ID remains stable along the recovery path and never turns into a fresh business operation.

## 19. Test Matrix and Warning Signs to Investigate

| Scenario | Expected Invariant |
|---|---|
| N distinct requests, valid deltas | No lost deltas, responses match a valid history |
| N copies of same ID/payload | Single side effect, replay results accurate |
| Same ID, different payload | Explicit conflict, no extra application |
| Same payload, different ID | Processed as distinct requests per scope |
| Replay after other requests | Returns original result per contract, total unchanged |
| Invalid or out-of-range delta | No new total or request record written |
| Wrong key type state | Clear data error, not treated as a valid replay |
| Client timeout after send | Unknown reconciled, never unconditionally reapplied |
| Dedup record expiry/loss | Behavior matches published deduplication window |
| Multiple JVMs/clients | Protection does not depend on a local Java lock |

Signs a test may be producing weak evidence:

- All requests share an outer `synchronized` block around the adapter, eliminating contention at Redis.
- Task exceptions are swallowed so fewer requests actually complete than expected.
- A test follows an earlier test and accidentally reuses an idempotency key.
- Assertions only check non-negativity after clamping negatives to 0, ignoring the sum of accepted amounts.
- Every retry generates a new ID so the test no longer exercises duplicate retries.
- Polling stops as soon as a desired state appears, leaving background tasks running that mutate it afterward.

Save seeds, payloads, barrier schedules, and result logs on failure so bugs stay reproducible. Prefer repeating multiple small groups rather than running one massive burst that exhausts threads/connections and hides logic bugs behind resource errors.

## 20. Practice Exercises and Self-Check Questions

Practice by adding a request generator that produces multiple distinct IDs, each with a fixed delta and several duplicate retries. A pure-Java reference model computes the sum by unique ID; after all tasks finish, compare Redis against the model and verify per-ID replay outputs. Save a fixed seed whenever a run fails.

Then add cases for same ID with different deltas, total limits, and a separate fault fixture to test unknown outcomes. Never write assertions relying on a specific thread winning when calls overlap.

Questions to answer:

1. Why does atomic `INCR` not make a retried request idempotent?
2. How does a concurrent starting gate differ from a barrier placed between `GET` and `SET`?
3. Why is a correct final total insufficient if individual caller responses are wrong?
4. Does the same payload with a different request ID always represent a duplicate?
5. When replaying an old request after newer requests, does the example return the original total or the current total?
6. How does a deduplication record's TTL bound the idempotency promise?
7. Does `Future.cancel(true)` prove a Redis command was never executed?
8. Does a script holding totals and request records in Redis make external emails/APIs execute exactly once?

A solid concurrency test suite checks data invariants, caller outcomes, and identity preservation across retries. Once unknown outcomes, payload conflicts, and deduplication history loss are also modeled, "concurrency safety" and "idempotency" become verifiable contracts rather than labels attached to a Redis command.