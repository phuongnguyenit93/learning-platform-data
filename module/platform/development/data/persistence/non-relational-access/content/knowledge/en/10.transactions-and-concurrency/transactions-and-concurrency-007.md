# Choosing Retries on Conflict and Bounding Retry Attempts

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications read and write data via MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). When multiple requests modify the same order, shopping cart, or inventory record, the database may detect **concurrent conflicts**; when a cluster changes leader, loses connectivity, or overloads, an operation can also fail transiently. An apparently simple answer is "retry," yet wrong retries can amplify contention, charge money twice, or leave the API hanging indefinitely.

The key issue is not merely **whether to retry or not**, but:

- **When is an error worth retrying?** Version conflicts differ from out-of-stock errors; timeouts differ from the server confirming a conditional write failed.
- **What should be retried?** Resending the exact write command, re-reading data and recomputing from scratch, re-running the whole transaction, or retrying only the commit step?
- **How many times and for how long?** Every request must have max attempts, an overall deadline, and a backoff policy.
- **How do we avoid duplicating effects?** The operation may already have committed before the response was lost; you need idempotency, command identifiers, and a decision-verification mechanism.
- **When unable to proceed, what do we report to the caller?** Distinguish business conflicts, overload, transient failures, and indeterminate outcomes.

This lesson focuses on retry choices in **the Java application layer and transaction boundaries**, without assuming one product's retry mechanism applies unchanged to another.

## 1. Why Do Conflicts Appear?

Suppose an order has `version = 7` and `status = "NEW"`. Two requests read the record concurrently:

~~~text
Time             Request A                 Request B
--------------------------------------------------------------
t0               reads version = 7        reads version = 7
t1               wants status = PAID      wants status = CANCELLED
t2               writes expected = 7      |
t3               succeeds, version = 8    |
t4               |                        writes expected = 7
t5               |                        mismatch -> conflict
~~~

If you write `UPDATE status = ...` without checking version or invariants, the later operation can overwrite the earlier one (*lost update*). One preventive approach is **optimistic concurrency control (OCC)**: each modification is accepted only if the value/version still matches what was read.

~~~text
Read (state, version)
       |
       v
Check business rules
       |
       v
Conditional write: version == expected
       |
       +---- succeeds: done
       |
       +---- mismatch: someone modified first
                         |
                         v
                read new state, re-evaluate
                business rules before deciding to retry
~~~

In the example above, Request B **should not automatically retry CANCELLED** after A has moved the order to `PAID` if business policy forbids canceling paid orders. A "conflict" signals that the old condition no longer holds; **it is not permission to bypass state rules**.

### 1.1. Two Contention Types to Distinguish

**Optimistic contention:** multiple clients read the same version, only one updates successfully; the losing client receives a failed conditional-write outcome and can consider re-reading. Examples include MongoDB `updateOne` with a `version` predicate, Cassandra lightweight transactions (LWT), Neo4j Cypher conditional updates, or Redis `WATCH`/`MULTI`/`EXEC` or compare-before-write Lua scripts.

**Resource/transaction-lock contention:** multiple transactions compete for locks, hit deadlocks, leader changes, serialization conflicts, or retryable transaction errors. Here you may need to **re-run the entire transaction** against a fresh snapshot rather than just resending a single statement.

Errors like "insufficient stock," "order already paid," or "user lacks permission" are **business outcomes** even when triggered concurrently with another request. Never retry them as infrastructure failures.

## 2. Classify Outcomes Before Defining Retries

Classification is the most important step of a retry policy. Driver **exceptions** and **unapplied conditional write results** are two distinct signal channels.

| Category | Situation | Should retry? | Required before next attempt |
| --- | --- | --- | --- |
| **Success** | Write acknowledged per contract | No | Return result; do not resend |
| **OCC conflict** | Version/expected value mismatch | Conditional | Read new state, re-check invariants; use new version |
| **Business state rejection** | Out of stock, order closed, permission limit | Usually no | Return business conflict/rejection to caller |
| **Transient failure** | Primary/leader switch, transient transaction error, unavailable replica | Conditional | Ensure operation is replay-safe; apply backoff and deadline |
| **Rate limit / overload** | System requests shedding load or excessive contention | Possibly, usually at a controlled layer | Honor published wait hints, reduce concurrency, apply backpressure |
| **Indeterminate write outcome** | Timeout/lost response after server may have committed | **Do not retry blindly** | Look up decision by operation ID, or retry only when idempotency guarantees safety |
| **Permanent error** | Schema mismatch, wrong type, missing permission, validation error | No | Fix request, config, or data |
| **Not found** | Record absent per authoritative read source | Not automatically | Return NotFound, unless workflow explicitly waits for appearance |

You can model a "retry decision" with three outcomes: `RetryFresh` (re-read and recompute), `RetrySame` (resend an operation proven safe), and `Stop` (return error/outcome). Some operations require `Reconcile`: lacking enough information to proceed before checking whether the prior decision committed.

### 2.1. "Conflict" Is Not Synonymous With "Transient"

A changed version can be a **resolvable** conflict: two users add two different items to a cart, so you can re-read and reapply the valid update. Conversely, two requests simultaneously moving an order from `NEW` into two mutually exclusive states leave the loser with a **business conflict**.

If you blindly retry whenever version differs, a request whose entitlement expired could repeatedly read and write even though the business rule no longer permits it. Such cases require a domain check **before deciding to retry**, not a pure backoff loop.

### 2.2. Write Timeouts Do Not Prove Write Failure

~~~text
Java client                  Database
    |      INSERT order#A      |
    | -----------------------> |
    |                          | commit succeeds
    |      response OK         |
    | <------ X network drop -- |
    |
    | timeout: client does not know if server committed
~~~

If the client creates a fresh `orderId` and resends, the system may create **two orders**. If the client sends the same command ID without server deduplication, effects can still duplicate (e.g., `INCRBY` on a balance or recording two events).

**Indeterminate/ambiguous outcome** must be an explicit design state. Before retrying, you need idempotency or the ability to inspect the persisted decision state.

## 3. Four Conditions for a Valid Retry

A retry should happen only when all four conditions hold simultaneously:

1. **A transient cause or resolvable conflict exists.** The driver reports an eligible retryable error, or OCC failed and business rules still allow acting from the fresh state.
2. **Replay is safe.** The operation has no unrepeatable side effects, or is backed by strong idempotency keys/conditional writes and deduplication.
3. **Budget remains.** Max attempts, request deadline, and caller-layer retry budgets have not been exhausted.
4. **The new attempt has a chance of succeeding.** Re-reading state, leader failover, or backoff can change conditions; immediately sending the exact same failing predicate against the exact same state only adds load.

If even one condition fails, **stop retrying** and return an honest result/error.

For example, in CAS:

~~~text
attempt 1: expected version 7 -> mismatch
read latest: version 8, status PAID
business rule: cannot CANCEL from PAID
=> stop: return Conflict, DO NOT try expected version 8 with CANCELLED
~~~

Conversely, an "update notes" operation on two independent fields may permit re-reading version 8, merging the user's change onto the fresh object, and trying expected 8. The difference lies in **business logic**, not retry count.

## 4. Bounding Attempts and Total Retry Duration

**Max attempts (*max attempts*) includes the initial attempt**, not just retries after failure. If configured as `maxAttempts = 3`, a request executes at most:

~~~text
attempt #1 (initial)
  -> valid failure
  -> wait
attempt #2 (retry 1)
  -> valid failure
  -> wait
attempt #3 (retry 2)
  -> succeed or stop permanently
~~~

If a framework uses `maxRetries`, the meaning may differ: `maxRetries = 2` might allow **3 attempts**. Document both concepts clearly in configs and metrics.

### 4.1. Use a Shared Deadline Instead of a Fresh Timeout per Attempt

Suppose an API allows at most **900 ms**. If each database call may wait 800 ms across 3 attempts, plus backoff, the API can drag on for several seconds after the caller already gave up. A sound policy budgets an **overall deadline** down to each call:

~~~text
Request deadline: 900 ms

attempt 1: 0..140 ms
backoff:   140..175 ms
attempt 2: 175..420 ms
backoff:   420..510 ms
attempt 3: 510..750 ms

Actual total = 750 ms <= 900 ms
Remainder reserved for processing and responding.
~~~

This schedule is illustrative, not a mandatory SLA for all workflows. Payment operations may need different timeouts and recovery flows; pure cache reads may use tighter budgets.

Key constraints:

- **Finite attempts**, e.g., 2–3 for short HTTP paths; there is no universal constant, so measure.
- **Overall deadline** starts when the request arrives and never resets per attempt.
- **Per-attempt timeout** never exceeds remaining request time.
- **Retry budget can be zero** when the cluster is overloaded or callers require fast responses.
- **Cancellation** must be honored; if the caller canceled, do not keep retrying a long workflow needlessly. However, client-side cancellation does not prove the server never committed.
- When attempts or deadline expire, **return a classified error** or indeterminate status; never misreport "not found."

### 4.2. Multi-Layer Retries Multiply Operations Rapidly

Suppose an API gateway, Java service, and driver each independently allow **3 attempts**. In the worst case, a single user request can generate up to:

\[
3 \times 3 \times 3 = 27
\]

calls at the lowest tier, before counting retries inside transactions. This is **retry amplification**: an already overloaded cluster receives even more requests and slows down further.

Assign **a clear retry owner layer** per failure type. For example, the driver may handle brief failover of safe operations; the service owns re-reading state and re-evaluating invariants after CAS conflicts; the gateway retries only contractually idempotent endpoints under a shared deadline and budget. When using libraries with built-in auto-retries, know **what they already retry and how many times** before adding another retry loop.

### 4.3. Aggregate Traffic Retry Budgets

Per-request attempt caps are still insufficient when thousands of requests collide on one hot key. A service-level **retry budget** can cap extra retry attempts relative to baseline requests over a time window, alongside concurrency limits, queue bounds, and circuit breakers.

For instance, target keeping retries below a defined fraction of traffic, measuring real ratios before choosing thresholds. Do not treat "20%" as a universal law; limits must fit throughput, SLOs, and operation types. When the budget runs out, shed/defer work or fail cleanly rather than adding another retry loop above.

## 5. Backoff and Jitter to Reduce Contention

Immediate retries cause all workers to read the same version and collide again. This is especially hazardous for **hot keys**, **high-contention LWTs**, transaction deadlocks, or recovering databases.

**Exponential backoff** increases wait duration after successive failures:

\[
b_k = \min(b_{\max}, b_0 \cdot 2^{k-1})
\]

where `b_0` is the base delay, `b_max` is the cap, and `k` is the retry number (starting at 1).

If all clients wait exactly 25, 50, 100 ms, they still retry in synchronized waves. **Jitter** adds randomness to spread retry times. With *full jitter*:

\[
wait_k \sim Uniform(0, b_k)
\]

Assuming `b_0=25 ms`, `b_max=200 ms`:

| Retry | Backoff cap | Full jitter drawn from |
| ---: | ---: | --- |
| 1 | 25 ms | 0–25 ms |
| 2 | 50 ms | 0–50 ms |
| 3 | 100 ms | 0–100 ms |
| 4 onward | Capped at 200 ms | 0–200 ms |

Backoff must never exceed the deadline. If the server provides a **`Retry-After`** hint or protocol-supported retry delay, the service can respect it within budget; do not invent values when the server provides none.

**Jitter does not alter correctness.** It only improves load behavior and reduces collision waves. For non-idempotent operations, waiting longer does not make resending safe.

## 6. Java: A Bounded Retry Loop Catching Specific Exceptions Only

A small helper can illustrate retries for **OCC conflicts already deemed retryable by business rules**. The example below allows up to 3 attempts within a 900 ms budget, with full-jitter backoff. It **catches only one explicit exception type**; all others propagate straight to the caller:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class RetryableConflict extends RuntimeException {
    RetryableConflict(String message) {
        super(message);
    }
}

final class ConflictRetry {
    private static final int MAX_ATTEMPTS = 3; // Includes the initial attempt.
    private static final long TOTAL_BUDGET_MS = 900;

    static <T> T run(Callable<T> operation) throws Exception {
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(TOTAL_BUDGET_MS);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (System.nanoTime() - deadline >= 0) {
                throw new TimeoutException("Retry deadline exceeded");
            }

            try {
                return operation.call();
            } catch (RetryableConflict conflict) {
                if (attempt == MAX_ATTEMPTS) {
                    throw conflict;
                }

                long capMillis = Math.min(
                    200L, 25L * (1L << (attempt - 1)));
                long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(capMillis + 1);

                long remainingNanos = deadline - System.nanoTime();
                if (remainingNanos <= 0) {
                    throw new TimeoutException(
                        "Retry budget exhausted after conflict");
                }

                long sleepNanos = Math.min(
                    remainingNanos,
                    TimeUnit.MILLISECONDS.toNanos(jitterMillis));
                TimeUnit.NANOSECONDS.sleep(sleepNanos);
            }
        }
        throw new AssertionError("Unreachable");
    }
}
~~~

**Intentional limitations of the example:**

- The helper illustrates attempt counting, monotonic-clock deadline checks, and jitter. **`operation.call()` still needs driver-level deadlines/timeouts**; a synchronous helper cannot forcibly abort a blocked database call. Operations completing past the deadline also require rules for reporting back to the caller.
- `Callable.call()` must **re-read state and check invariants inside every attempt** when used for CAS; merely re-invoking the same `expectedVersion=7` command is not enough.
- If the thread is interrupted while sleeping, `InterruptedException` propagates rather than being swallowed. Upper application layers can restore the interrupt flag if translating that exception.
- In production, inject configuration, clock/scheduler, and metrics via dependency injection; avoid a single global retry helper shared across cache GETs and payment POSTs.
- Write timeouts where the server may have committed **must never be mapped to `RetryableConflict`**. Those require dedicated idempotency/reconciliation.

### 6.1. Where to Place Business Retry Conditions

Example:

~~~java
OrderResult changeStatus(OrderKey key, String requestedStatus) throws Exception {
    return ConflictRetry.run(() -> {
        OrderState current = repository.loadRequired(key); // Re-read.

        if (!policy.canTransition(current.status(), requestedStatus)) {
            // Do not retry: business rule forbids transition.
            throw new BusinessConflict("Invalid status transition");
        }

        boolean updated = repository.compareAndSet(
            key, current.version(), requestedStatus);

        if (!updated) {
            // Only OCC conflicts can be re-evaluated.
            throw new RetryableConflict("Version changed concurrently");
        }
        return new OrderResult(key, requestedStatus);
    });
}
~~~

`OrderState`, `OrderResult`, `repository`, `policy`, and `BusinessConflict` are **application-defined types/abstractions**; the snippet shows logic structure rather than a standalone compilable file. A real service must handle when the version changed yet **the new condition is still valid**, when an equivalent command already ran, or when the record was deleted.

**Do not send emails, call payment gateways, or publish unguarded events inside a re-runnable closure.** If the helper runs the closure 3 times, external side effects may fire 3 times while only one database update succeeds.

## 7. MongoDB: Optimistic Concurrency and Transaction Retries

MongoDB supports atomic operations on **a single document**, letting you embed version predicates into the filter. This is a simple way to avoid lost updates when updating an order.

### 7.1. CAS With `updateOne` and `version`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import com.mongodb.client.result.UpdateResult;

// orders: MongoCollection<Document>
// key: OrderKey; expectedVersion read from prior document.
UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", key.orderId().toString()),
        Filters.eq("tenantId", key.tenantId()),
        Filters.eq("version", expectedVersion)),
    Updates.combine(
        Updates.set("status", "PAID"),
        Updates.inc("version", 1L))
);

if (result.getMatchedCount() == 1L) {
    // Filter matched and update was accepted.
} else {
    // Record may be absent or version changed.
    // Re-read to distinguish NotFound from VersionConflict.
}
~~~

When `matchedCount == 0`, **do not immediately assume "the previous attempt succeeded."** The record may not exist, tenant may mismatch, or someone else may have bumped the version. Re-read, inspect state, operation ID, and invariants before deciding to retry.

`updateOne` with a version filter works well for one document; it does not cover multi-collection workflows, message publishing, or external payments. If the update condition also checks `available >= quantity`, apply the appropriate update operator in **the same atomic operation** rather than splitting check and update.

### 7.2. Retryable Writes and Transaction Callbacks

The MongoDB Java Driver supports **retryable writes** for eligible operations per topology/config; certain transient errors are retried by the driver without an application loop. That mechanism **does not replace business-command idempotency**, especially when commands span DB writes, external service calls, and events.

With multi-document transactions, MongoDB distinguishes error labels such as:

| Label | Typical handling | What not to do |
| --- | --- | --- |
| `TransientTransactionError` | The transaction may need to be **re-executed from the start** in a fresh session/transaction per driver guidance | Retrying one statement inside an already-failed transaction without restarting |
| `UnknownTransactionCommitResult` | Commit outcome is uncertain; **retrying the commit** per driver semantics may be appropriate | Immediately re-running the entire business command with new IDs or new side effects |

`withTransaction` in the MongoDB Java Driver implements documented retry mechanics for eligible cases. When using transaction callbacks, **the callback can run multiple times**: it must contain no unguarded external side effects. If controlling commit manually, follow error-label guidance and time limits rather than assuming every `MongoException` is retryable.

A write may have committed even though the client receives a network timeout; use an **operation ID**, unique constraint, or transaction outcome record to verify. MongoDB transactions wrap only MongoDB operations within transaction scope—never Redis, Cassandra, Neo4j, or payment systems.

### 7.3. When Contention Is Too High

If thousands of requests update a "total views" document via CAS, many will read the same version and fail, even though the domain only needs an increment. Where appropriate, an **atomic increment** like `$inc` on one document is better than a read–modify–write retry loop. For stock deductions, you still need bounds checks to prevent going negative if invariants demand it.

Do not build retry loops to patch over an unsuitable **hot-document** data model. Consider splitting aggregates, per-key serialized queues, or moving totals into projections depending on consistency needs.

## 8. Redis: `WATCH`/`MULTI`/`EXEC`, Lua, and Retry Limits

Redis processes commands sequentially on an instance and offers many atomic primitives, yet a client-side **GET then SET** workflow is two separate operations vulnerable to lost updates.

### 8.1. Optimistic Transactions With `WATCH`

~~~text
WATCH order:shop-7:91
HGET order:shop-7:91 version
HGET order:shop-7:91 status

... Java evaluates business rules and builds update ...

MULTI
HSET order:shop-7:91 status PAID
HINCRBY order:shop-7:91 version 1
EXEC
~~~

If the watched key changes between `WATCH` and `EXEC`, `EXEC` does not apply the transaction per Redis semantics and the client receives an aborted-transaction signal. Then:

1. Exit the old transaction context and re-read state.
2. Re-evaluate rules against fresh data.
3. If still valid, retry with a fresh `WATCH`, bounded by attempts/deadline.
4. If budget is exhausted or the business rule no longer holds, stop.

In Java Lettuce/Jedis, keep **the same dedicated connection** across `WATCH–MULTI–EXEC`, manage transaction state cleanly, and never share the connection so concurrent requests interleave into the transaction. Redis Cluster also restricts multi-key operations across hash slots. If `WATCH`/`EXEC` is unsupported as needed for your topology, pick another model.

### 8.2. An Atomic Lua Script to Cut Down Retry Loops

When both the check and update live on **one Redis Hash**, combine them into a script:

~~~lua
-- KEYS[1] = "order:shop-7:91"
-- ARGV[1] = expectedVersion, ARGV[2] = newStatus
local rawVersion = redis.call("HGET", KEYS[1], "version")
if not rawVersion then
    return -1 -- missing key/version field; classify in application
end

if tonumber(rawVersion) ~= tonumber(ARGV[1]) then
    return 0 -- conflict: version mismatch
end

redis.call("HSET", KEYS[1], "status", ARGV[2])
redis.call("HINCRBY", KEYS[1], "version", 1)
return 1 -- applied during script execution
~~~

Java with Lettuce example:

~~~java
import io.lettuce.core.ScriptOutputType;

// redis is a configured String/String connection.
Long outcome = redis.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] { "order:shop-7:91" },
    Long.toString(expectedVersion),
    "PAID"
);

if (outcome == 1L) {
    // Condition matched; script executed the update on the target instance.
} else if (outcome == 0L) {
    // Conflict: re-read and decide whether to retry.
} else {
    // -1: check whether key/field is missing or data is corrupted.
}
~~~

Here `script` contains the Lua source above; loading/`EVALSHA` is omitted. All keys touched by the script must be passed via `KEYS`; do not dynamically construct hidden keys inside Lua. In Redis Cluster, multi-key scripts must obey hash-slot requirements.

Combining check and write into a script creates **one atomic attempt** on the executing Redis instance; it does not make the operation automatically durable across failovers. If the response is lost after the script ran, the client times out without knowing whether it applied; retrying with the old `expectedVersion` may report a conflict, yet **that conflict does not prove this client's own earlier command committed**. When certainty is needed, record an operation ID/dedupe decision in an appropriate boundary or reconcile at the authoritative source.

### 8.3. Prefer Suitable Primitives Over Excessive Retries

If business logic only increments counts, `INCRBY` avoids CAS conflicts. For "set only if absent," `SET ... NX` beats read then `SET`. However, for **non-idempotent** commands like `INCRBY`, never blindly retry after a timeout because the operation may already have run.

If many clients continuously contend on one key, consider per-key concurrency limits or serializing decisions through a dedicated stream. Backoff helps, yet cannot substitute for fixing the access pattern.

## 9. Cassandra: LWT `[applied]` Reporting and Contention Overhead

Cassandra supports **lightweight transactions (LWT)** for conditional operations, typically using `IF`/`IF NOT EXISTS`. This is an OCC/compare-and-set mechanism within supported CQL scope; it incurs consensus/coordination overhead different from ordinary writes.

### 9.1. Conditional Update Example

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id  uuid,
    status    text,
    version   bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

UPDATE orders_by_id
SET status = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF version = ?;
~~~

Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: properly initialized and shared CqlSession.
PreparedStatement cas = session.prepare(
    "UPDATE orders_by_id SET status = ?, version = ? " +
    "WHERE tenant_id = ? AND order_id = ? IF version = ?"
);

long expectedVersion = state.version();
Row result = session.execute(cas.bind(
    "PAID", expectedVersion + 1,
    key.tenantId(), key.orderId(), expectedVersion
)).one();

if (result == null) {
    throw new IllegalStateException("Missing conditional result");
}

boolean applied = result.getBoolean("[applied]");
if (applied) {
    // Condition met and LWT applied.
} else {
    // Version/condition mismatch.
    // Re-read state and evaluate business rules before retrying.
}
~~~

This snippet assumes `state` and `key` came from a valid prior read. If a row lacks `version` or was deleted, handle `INSERT ... IF NOT EXISTS`, missing-row states, and schema migrations separately.

When LWT returns `[applied] = false`, it is a **failed-condition outcome**, not a network exception for a driver to automatically "fix" via retry. Re-read the version and retry **only if business rules allow**. Never bump the version using stale knowledge without re-reading.

### 9.2. Consistency and Serial Consistency

LWT has both regular consistency and **serial consistency** (such as `SERIAL` or `LOCAL_SERIAL` depending on topology). With the Java Driver, configure both on statements per API and check replica/DC boundaries alongside your Cassandra version docs. Setting `QUORUM` read/write on regular operations **does not replace LWT** when concurrent compare-and-set is needed.

Under contention, LWT can suffer **high latency**, rejection due to coordination failure, or internal protocol retries. An unbounded service retry loop will heat up a hot key even further. Cap attempts, measure `applied=false` rates, and design fallbacks when quorum/serial consistency cannot be met within SLOs.

### 9.3. LWT Timeouts: Never Loop Blindly

If an LWT times out, the client **cannot assume the conditional update was not applied**. Even if a retry with the old `expectedVersion` returns `[applied] = false`, that could be because the prior attempt incremented the version, or because another client wrote.

For critical business decisions, design an **operation ID** and persisted-decision lookup, or use an authoritative source with well-protected invariants. Distinguish:

- Validly received `[applied] = false`: condition did not match on that attempt.
- Timeout/Unavailable exception: outcome may be indeterminate depending on error type and timing.
- Validly received `[applied] = true`: update confirmed per chosen LWT semantics.

If an operation must modify multiple partitions, single-partition LWT **does not create a multi-partition ACID transaction** like a relational database; the business flow still needs choreography/sagas/durable decision records.

## 10. Neo4j: Managed Transactions May Automatically Replay Callbacks

The Neo4j Java Driver provides **managed transactions** like `Session.executeWrite(...)`, which can retry the transaction function when hitting driver-classified transient errors up to a configured retry timeout. This is convenient, yet requires callbacks **to be safe to execute multiple times**.

### 10.1. Updating Version in Cypher

~~~cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
WHERE o.version = $expectedVersion
SET o.status = $newStatus,
    o.version = $expectedVersion + 1
RETURN o.version AS newVersion;
~~~

In Java:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;

boolean updateNeo4jStatus(
        Driver driver, OrderKey key,
        long expectedVersion, String newStatus) {
    try (var session = driver.session()) {
        return session.executeWrite(tx -> {
            var result = tx.run(
                "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "WHERE o.version = $expectedVersion " +
                "SET o.status = $newStatus, " +
                "    o.version = $expectedVersion + 1 " +
                "RETURN o.version AS newVersion",
                Values.parameters(
                    "tenantId", key.tenantId(),
                    "orderId", key.orderId().toString(),
                    "expectedVersion", expectedVersion,
                    "newStatus", newStatus
                )
            );
            return result.hasNext();
        });
    }
}
~~~

In this code, a query returning no records could mean **missing node** or **version mismatch**; the caller must re-read or run a classifying query. A uniqueness constraint on the business key is required; otherwise, multiple nodes with the same ID could be updated unintentionally.

### 10.2. Two Distinct Retry Mechanisms

**Driver retries:** `executeWrite` can re-run the callback when a transaction encounters a transient error. Configure retry duration limits per driver version and respect overall request deadlines. Never wrap `executeWrite` in an indiscriminate "retry all exceptions" loop, which multiplies executions.

**Retrying CAS mismatches:** in `updateNeo4jStatus`, the callback returns `false` normally when `MATCH` fails the version check. The driver **does not know** that is a business conflict to re-read, evaluate rules, and retry. If the application wants to retry, the service must run its own bounded OCC loop from the fresh state.

**Do not do inside a transaction callback:** send emails, invoke payment gateways, write Redis/Cassandra, or mutate non-idempotent process state assuming the callback executes only once. For external effects outside Neo4j, use an outbox or an appropriate deduplication/reconciliation mechanism.

### 10.3. Deadlocks and Transaction Failures

Neo4j can raise transient errors during lock/transaction contention or leader switches. When retried by the driver, the callback must **re-run DB logic in the fresh transaction**, without improperly reusing failed entity/transaction objects. If a business invariant no longer holds, return a business conflict instead of waiting for retry timeouts or sending duplicates.

Bookmarks and routing support certain cluster read-after-write needs, yet **do not turn callbacks into exactly-once side effects for external systems**. Safety still relies on idempotency contracts and concrete commit boundaries.

## 11. Idempotency: Essential When Retrying Write Operations

**Idempotent** means executing an operation multiple times with the same intent does not alter the business outcome beyond one execution. For example, setting a fixed status can be state-idempotent if there are no side effects; adding money via `INCRBY 100` is not. Yet even a seemingly idempotent **`SET status=PAID`** can trigger duplicate notifications or events if side effects sit outside the write.

API designs typically attach a caller-generated **operation ID/idempotency key** kept identical across retries:

~~~java
import java.util.UUID;

record ConfirmPaymentCommand(
    UUID operationId,
    UUID orderId,
    long amountMinor,
    String currency
) {}

sealed interface CommandOutcome
    permits CommandOutcome.Committed,
            CommandOutcome.Rejected,
            CommandOutcome.Indeterminate {

    record Committed(UUID operationId) implements CommandOutcome {}
    record Rejected(String reason) implements CommandOutcome {}
    record Indeterminate(UUID operationId) implements CommandOutcome {}
}
~~~

**The guarantee does not come from having a UUID**, but from the backend persisting a **decision record** or appropriate unique constraint/dedupe, protected within **the same atomic/transactional boundary** as the business mutation when required. Every arrival of the same `operationId` must:

1. Look up the stored decision. If `Committed`, return the same outcome instead of re-applying the effect.
2. If `Rejected` was finalized, return the reason per contract.
3. If `InProgress`/`Indeterminate`, reconcile or wait within bounds; never spawn a new command with a different ID.
4. Start fresh work only when no decision exists and the algorithm prevents concurrent races on the same key.

A "dedupe record" written **after** debiting money can still be unsafe if the process crashes between steps. Conversely, writing `InProgress` beforehand requires recovery logic so crashes do not leave keys locked forever. No single Redis-key trick automatically gives **exactly-once across multiple databases and external APIs**.

### 11.1. Distinguish Statement Idempotency From Workflow Idempotency

| Operation | Under what condition is retry safe? | Hazards to check |
| --- | --- | --- |
| `GET` by ID | Usually safe on transient errors, within freshness/SLO | Extra load, stale reads, deadline bounds |
| MongoDB `set(status)` | With version/state predicate or proper operation ID | Calling side effects multiple times in service layer |
| Redis `INCRBY` | Only when dedup/decision is guaranteed | Double increment if response is lost |
| Cassandra `IF version = ...` | Can re-read, classify applied and opId | Timeout leaves prior application unknown |
| Neo4j `executeWrite` | Callback contains only replay-safe DB ops | Driver + service nested retries, external side effects |
| Payment gateway call | Use provider-supported idempotency token and query decision status | Double charge or conflicting responses |

**Idempotency key retention (TTL)** is also a business choice: if the key expires while the caller can still retry, the operation can run a second time. Retention, key partitioning, and reconciliation must match the workflow's lifetime.

## 12. Transaction Boundaries and External Side Effects

A very common bug:

~~~text
begin transaction
  update order
  call payment gateway        <-- external non-DB effect
  publish event               <-- external non-DB effect
commit

If commit/transaction retries:
  payment and event may already have occurred.
~~~

Even when a MongoDB transaction or Neo4j managed transaction guarantees rolling back changes **inside that database**, it cannot roll back an HTTP call that reached a payment gateway or a message already processed by another consumer.

Alternative design:

~~~text
Authoritative DB transaction
  +-- check invariant, save decision with operationId
  +-- save corresponding outbox event
commit
        |
        v
Worker reads outbox and publishes with fixed eventId
        |
        v
Consumer deduplicates and applies idempotently
~~~

**Transactional outbox** fits when events can be saved **in the same transaction** as the business decision. If using stores that cannot share one transaction for main data and outbox, use another flow such as sagas, durable logs, or a recoverable decision source. Never claim outbox guarantees "exactly once" for every consumer; delivery may be **at-least-once**, and receivers still need deduplication.

### 12.1. Retrying Outside a Transaction Still Requires Re-Verifying Invariants

After a transaction fails on conflict, data may have changed beyond a mere version bump. For example, a cart with a limited-quantity promotion: recompute price/discount from the fresh snapshot rather than just swapping `expectedVersion` and resending a total computed from stale data.

When re-reading and recomputing, honor **business-policy expiration** (expired promo codes, changed prices, revoked permissions). This makes a new attempt **not entirely identical** to the prior one; the service must specify whether the outcome may differ from initial calculations.

## 13. Controlling Hot Keys, Livelock, and Retry Storms

When hundreds of clients hit the same row, all can read version `n`; one wins, and the rest read version `n+1` and collide again. Even with per-client backoff, total attempts can skyrocket. Repeated failing attempts making no useful progress amount to application-level **livelock**.

Remediation options by severity:

| Symptom | Approach to consider | Trade-offs |
| --- | --- | --- |
| Rare occasional conflicts | OCC + 1–2 retries with jitter | Simple code, low latency under low contention |
| Shared hot order/stock key | Limit per-key concurrency, queue/serialize commands | Lower parallelism, avoids wasteful racing |
| Counters not needing read–modify–write | Atomic increment / suitable primitive | Must keep non-idempotent retries safe |
| Many clients claiming the last resource | Conditional update / LWT / centralized decision | Can reject when consensus is unavailable |
| Frequent transaction deadlocks | Standardize access order, shorten transactions, narrow lock scope | May require code/schema changes |
| System under overload | Backpressure, retry budgets, circuit breakers, load shedding | Some requests rejected early to keep the whole system stable |

**Raising `maxAttempts`** is not a default fix. If conflicts stem from a hot key, raising attempts might lower error rates for a few callers while reducing useful throughput due to excessive retries and I/O.

### 13.1. Avoiding Starvation and Unfairness

A worker can repeatedly lose CAS races against faster peers. Jitter and attempt caps improve relative fairness, yet do not guarantee every request succeeds. For domains requiring strict order fairness, you may need **per-key queues, sequencers, or dedicated scheduling**—which also requires handling worker crashes and command replay.

Do not treat leased distributed locks as a magic wand for every race. If a lock expires while the old worker is still running, a new worker can start and both can write. When locks guard invariants, pair them with **fencing tokens** checked by the authoritative store and idempotent operations.

## 14. Exposing Retry Failures in Java/HTTP APIs

Not every unsuccessful ending is HTTP `500`, nor is every conflict `409`. Response rules must align with API contracts and decision state.

| Situation | Suggested API behavior | Why |
| --- | --- | --- |
| Update succeeds | `200 OK`/`204 No Content` per API | Confirmed outcome |
| `If-Match`/ETag version mismatch | `412 Precondition Failed` | Client precondition no longer holds |
| Business rule conflict | `409 Conflict` | Current state does not allow the action |
| Throttled due to overload | `429 Too Many Requests` or `503 Service Unavailable` | Can include `Retry-After` if known |
| Insufficient quorum / no leader | `503 Service Unavailable` or suitable 5xx | Never pretend the update succeeded |
| Retry budget exhausted during CAS conflict | `409` or dedicated concurrency error per contract | Caller may need to re-read/display fresh state |
| Write sent, commit outcome unknown | `PENDING`/`INDETERMINATE` status, lookup API by operation ID | Neither confirm success nor falsely claim failure |
| Invalid arguments / missing auth | `400`/`401`/`403` as appropriate | Retrying won't help without changing input/auth |

If using `202 Accepted` for async work, provide a **queryable job/status resource** and a firm commitment that the request was "durably accepted for processing"—never use `202` to disguise a timeout where you do not know whether the server persisted anything. For `Indeterminate` results, the API must communicate **ambiguity** and how to poll/reconcile, rather than returning a bare HTTP status without an operation ID.

### 14.1. Never Catch Broadly and Force to "Conflict"

Pattern to avoid:

~~~java
try {
    repository.save(order);
} catch (Exception ignored) {
    return ResponseEntity.status(409).build();
}
~~~

That `catch` block could catch `AuthenticationException`, timeouts, codec errors, schema issues, or `NullPointerException`. Returning `409` for all of them drives users into endless retries that never fix the root cause, while hiding operational failures from monitoring.

Classify errors at **the adapter or service error boundary**, retrying only verified categories. When translating driver exceptions into domain exceptions, preserve causes and helpful metadata, yet **never log connection secrets or sensitive payloads**.

## 15. Observability: Are Retries Actually Helping?

Retry policies must be verified with production telemetry. Recommended metrics:

- `operation_attempts_total` by operation type, backend, outcome, and attempt number (avoid `orderId` labels).
- `operation_retry_total` by reason: CAS conflict, transient transaction, unavailable replica, rate limit.
- `operation_retry_exhausted_total` and `retry_budget_rejected_total`.
- `operation_indeterminate_total` and count of successfully reconciled commands.
- `operation_latency`/`attempt_latency` (p50, p95, p99), including backoff wait time.
- `cas_conflict_rate` / ratio of `[applied]=false` in Cassandra, `matchedCount=0` after MongoDB CAS, or aborted `EXEC` in Redis.
- `transaction_replay_count` for drivers with callback retries; count blocked/deduped external side effects.
- `hot_key_contention` aggregated by heat buckets to avoid exploding metric cardinality.

Define **retry success rate**:

~~~text
retry_success_rate =
  requests succeeding after at least one retry /
  requests having at least one retry
~~~

Evaluate this alongside **latency and retry amplification**. A 99% retry success rate accompanied by multi-fold p99 latency spikes, DB overload, and caller timeouts is still a bad policy. Track **useful work**: valid committed business commands per unit of consumed resources.

### 15.1. Tracing an Operation Across Attempts

~~~text
operationId: same UUID across all attempts
attempt: 1 / 2 / 3
backend: mongodb / redis / cassandra / neo4j
phase: read / condition / commit / reconcile
failureKind: OCC_CONFLICT / TRANSIENT / INDETERMINATE / PERMANENT
remainingDeadlineMs: ...
backoffMs: ...
outcome: COMMITTED / REJECTED / UNKNOWN
~~~

In logs/traces, distinguish `retrying commit` from `restarting transaction` and `recomputing after conflict`. Never log tokens, passwords, or sensitive payment details; hash/redact identifiers as required.

## 16. Retry and Concurrency Test Suite

Testing a single happy-path write is insufficient. Include **unit tests** for classifiers/budgets and **integration/fault-injection tests** against real drivers and topologies.

| Test case | How to trigger | What to verify |
| --- | --- | --- |
| Two clients editing same version | Read same version then send competing CAS | Only one conflicting change applies; loser re-reads and checks rules |
| Unresolvable conflict | One moves to PAID, other tries CANCEL | Loser returns business conflict; no infinite retry loop |
| Resolvable conflict | Two requests edit independent fields | Retry picks up fresh state without losing first update |
| Exhausted attempts | Backend always returns conflict | Exact total attempt count including initial attempt, no extra attempt |
| Deadline shorter than total backoff | Simulate clock/latency | Stops cleanly at deadline; per-attempt timeouts propagated |
| 100 contenders on one key | Concurrent load run | Backoff/jitter smooths spikes; no retry storm |
| Timeout after server commit | Drop successful response | No duplicate write on same operation ID retry; decision reconciled |
| Driver with auto-retry | Inject transient failure | No uncontrolled nested retry loops |
| MongoDB transaction replay | Induce transient error on supported topology | Callback does not call payment/email multiple times |
| Redis WATCH aborted | Another client mutates key before `EXEC` | Aborted detected cleanly, state re-read or stopped within budget |
| Cassandra LWT `[applied]=false` | Two requests racing same version | Loser does not misclassify as server error/timeout |
| Neo4j transient transaction | Trigger retryable error in staging | Callback is replay-safe, constraints hold |
| Request canceled during backoff | Cancel/interrupt worker | Stops unnecessary attempts; already-sent writes still reconciled |
| Failover or network partition | Controlled fault injection in staging | Unknown is not mistaken for Rejected or NotFound |

For randomized backoff, unit tests should **inject a scheduler/random source** or assert backoff bounds rather than relying on real `sleep` calls that make tests flaky. Integration tests should count real database commands executed, not just service callback invocations, because drivers may retry underneath.

## 17. Exercise: Choosing a Strategy for an Ordering System

A Java system uses:

- **MongoDB:** stores `Order` as primary source; each document has `version`, `status`, and `operationId` where appropriate.
- **Redis:** caches carts and view counts; some keys use `WATCH` or Lua scripts.
- **Cassandra:** stores customer history projections; one secondary business operation uses LWT to claim a unique record.
- **Neo4j:** updates `(Customer)-[:PLACED]->(Order)` relationships via managed transactions.

Three requests arrive close together: A confirms payment, B cancels the order, and C reads status and prepares to send an email. Meanwhile, MongoDB steps down its primary right as A sends its command, dropping the response.

**Requirements:**

1. Draw a timeline for A and B both reading `version = 7`; specify which updates are permitted after one wins CAS. Identify which business conflicts **should not be retried**.
2. Propose a `maxAttempts` and overall deadline policy for the interactive endpoint, detailing per-attempt timeouts, full jitter, and why infinite retries are forbidden. Compute max attempts across three retry layers and propose how to curb amplification.
3. Design `operationId` for the payment command and specify where to store decisions/dedup alongside order state. Explain how to handle **post-commit timeout** without triggering a second payment.
4. Write a MongoDB `updateOne` condition using `_id`, `tenantId`, and `version`. Distinguish `matchedCount=0` from transient exceptions.
5. Choose among Redis `INCRBY`, `SET NX`, `WATCH`, and Lua for two use cases: incrementing view counts and updating a versioned cart status. State risks if the response is lost.
6. Write CQL LWT `IF version = ?` and explain the difference among `[applied] = false`, unavailable, and timeout. Why cannot these three states be treated identically?
7. Write Neo4j `executeWrite` updating the relationship with proper versioning/constraints. Point out where emails or payments must not be invoked inside the callback.
8. Design a 100-client contention test measuring conflict rate, p99 latency, retries, valid writes, duplicate side effects, and exhausted retry budgets.

A strong solution identifies **who owns retries**, **which operations are replayable**, **what data must be re-read**, **where stopping conditions lie**, and **what evidence confirms a command committed**.

## 18. Operational Principles

Retries in distributed NoSQL systems are a **policy about correctness and resources**, not a mechanism to hide exceptions. On OCC conflicts, re-read state and re-evaluate invariants; on transient errors, retry only if the operation is replay-safe; on unknown commit outcomes, use idempotency/reconciliation instead of blind resends.

In **MongoDB**, distinguish document CAS, retryable writes, and transaction error labels; in **Redis**, distinguish aborted `WATCH`, atomic scripts, and replication/failover limits; in **Cassandra**, distinguish LWT `[applied] = false` from timeouts/unavailable; in **Neo4j**, remember managed transactions can replay callbacks without safely replaying external side effects.

In **Java**, enforce finite attempts, overall deadlines, per-attempt timeouts, jittered backoff, retry budgets, and metrics; stop early when business rules no longer permit the action. **Timely retries are helpful; retries without safety proofs or stopping bounds can corrupt data and take down the entire system.**
